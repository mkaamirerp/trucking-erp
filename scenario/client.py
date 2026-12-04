"""Small HTTP client for the Scenario 01 isolated environment only (127.0.0.1:8100)."""
import json, os, urllib.request, uuid
from http.cookiejar import CookieJar

BASE = "http://127.0.0.1:8100"
HOST = "pytest.truckerp.me"


class Client:
    def __init__(self, login: bool = True):
        self.cookies: dict[str, str] = {}
        if login:
            env = dict(l.strip().split("=", 1) for l in open(os.path.expanduser("~/f01/admin.env")))
            self.ok("POST", "/api/v1/auth/login", {"email": env["F01_ADMIN_EMAIL"], "password": env["F01_ADMIN_PASSWORD"]})

    def call(self, method, path, body=None, files=None):
        headers = {"Host": HOST, "Origin": f"https://{HOST}"}
        data = None
        if files:
            b = uuid.uuid4().hex
            parts = []
            for k, v in (body or {}).items():
                parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
            for k, (name, content, ctype) in files.items():
                parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n'.encode() + content + b"\r\n")
            data = b"".join(parts) + f"--{b}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={b}"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
            if "csrf_token" in self.cookies:
                headers["X-CSRF-Token"] = self.cookies["csrf_token"]
        req = urllib.request.Request(BASE + path, method=method, data=data, headers=headers)
        try:
            res = urllib.request.urlopen(req, timeout=90)
        except urllib.error.HTTPError as err:
            res = err
        for c in res.headers.get_all("Set-Cookie") or []:
            k, v = c.split(";", 1)[0].split("=", 1)
            self.cookies[k] = v
        raw = res.read()
        try:
            return res.status, json.loads(raw)
        except ValueError:
            return res.status, raw[:300]

    def ok(self, method, path, body=None, files=None):
        status, out = self.call(method, path, body, files)
        if status >= 300:
            raise RuntimeError(f"{method} {path} -> {status}: {json.dumps(out, default=str)[:900]}")
        return out
