"""Tiny SMTP sink for the disposable test run (the stdlib smtpd module is gone in Python 3.12+ and aiosmtpd is not installed).
Stores every accepted message; behaviour is scripted per recipient/mode so failure paths are real SMTP replies, not mocks of our code."""
from __future__ import annotations

import socketserver
import threading


def _make_ctx():
    import datetime, ipaddress, os, ssl, tempfile
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
            .sign(key, hashes.SHA256()))
    d = tempfile.mkdtemp(prefix="sink-")
    cf, kf = os.path.join(d, "c.pem"), os.path.join(d, "k.pem")
    open(cf, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    open(kf, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(cf, kf)
    return ctx, cf


class Sink:
    def __init__(self, user="mailer", password="s3cret-synthetic"):
        self.user, self.password = user, password
        self.messages: list[dict] = []
        self.reject_rcpt: dict[str, int] = {}     # address -> reply code (550 permanent, 451 temporary)
        self.fail_data_with: int | None = None
        self.accept_login = True
        self.any_user = False          # accept any login name with the right password (real mailboxes log in with their own address)
        self.lock = threading.Lock()
        self.ctx, self.cafile = _make_ctx()
        sink = self

        class H(socketserver.StreamRequestHandler):
            def reply(self, line):
                self.wfile.write((line + "\r\n").encode()); self.wfile.flush()

            def handle(self):
                self.reply("220 sink ESMTP")
                mail_from, rcpts, authed, tls_on = None, [], False, False
                while True:
                    line = self.rfile.readline()
                    if not line:
                        return
                    cmd = line.decode("utf-8", "replace").strip()
                    up = cmd.upper()
                    if up.startswith("EHLO") or up.startswith("HELO"):
                        self.wfile.write(b"250-sink\r\n250-STARTTLS\r\n250 AUTH PLAIN LOGIN\r\n" if not tls_on else b"250-sink\r\n250 AUTH PLAIN LOGIN\r\n"); self.wfile.flush()
                    elif up == "STARTTLS":
                        self.reply("220 ready")
                        raw_sock = self.connection
                        self.connection = sink.ctx.wrap_socket(raw_sock, server_side=True)
                        self.rfile = self.connection.makefile("rb"); self.wfile = self.connection.makefile("wb", 0)
                        tls_on = True; mail_from, rcpts = None, []
                    elif up.startswith("AUTH PLAIN"):
                        import base64
                        parts = base64.b64decode(cmd.split()[2]).split(b"\x00")
                        ok = sink.accept_login and (parts[-2] == sink.user.encode() or sink.any_user) and parts[-1] == sink.password.encode()
                        authed = ok
                        self.reply("235 ok" if ok else "535 5.7.8 authentication failed")
                    elif up.startswith("AUTH LOGIN"):
                        import base64
                        self.reply("334 VXNlcm5hbWU6"); u = base64.b64decode(self.rfile.readline().strip())
                        self.reply("334 UGFzc3dvcmQ6"); p = base64.b64decode(self.rfile.readline().strip())
                        authed = sink.accept_login and (u.decode() == sink.user or sink.any_user) and p.decode() == sink.password
                        self.reply("235 ok" if authed else "535 5.7.8 authentication failed")
                    elif up.startswith("MAIL FROM"):
                        mail_from, rcpts = cmd[10:].strip("<> "), []; self.reply("250 ok")
                    elif up.startswith("RCPT TO"):
                        a = cmd[8:].strip().strip("<>").split(">")[0].strip("<> ")
                        code = sink.reject_rcpt.get(a.lower())
                        if code:
                            self.reply(f"{code} recipient refused")
                        else:
                            rcpts.append(a); self.reply("250 ok")
                    elif up == "DATA":
                        if sink.fail_data_with:
                            self.reply(f"{sink.fail_data_with} data refused"); continue
                        self.reply("354 go")
                        buf = []
                        while True:
                            l = self.rfile.readline()
                            if l in (b".\r\n", b""):
                                break
                            buf.append(l[1:] if l.startswith(b"..") else l)
                        with sink.lock:
                            sink.messages.append({"from": mail_from, "rcpts": list(rcpts), "raw": b"".join(buf)})
                        self.reply("250 queued")
                    elif up == "QUIT":
                        self.reply("221 bye"); return
                    elif up in ("RSET", "NOOP"):
                        self.reply("250 ok")
                    else:
                        self.reply("502 not implemented")

        class S(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.server = S(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown(); self.server.server_close()
