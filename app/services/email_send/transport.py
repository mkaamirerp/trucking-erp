"""SMTP transport that exposes the three phases the worker needs (blocking calls; the worker runs them in an executor).

  1. ``open()``       connect, STARTTLS/TLS, login            (nothing sent; failure = safe to retry)
  2. ``rcpt(...)``    MAIL FROM + one RCPT per address        (nothing sent; per-recipient reply recorded)
  3. ``data(msg)``    DATA                                    (point of no return: the hand-over marker is committed BEFORE this)

Outcome mapping follows TR-07: the final DATA reply decides the accepted recipients; a refused RCPT is that recipient's own outcome.
"""
from __future__ import annotations

import smtplib
import socket
import ssl
from dataclasses import dataclass, field


@dataclass
class SmtpSettings:
    host: str
    port: int
    security: str          # 'starttls' | 'tls' | 'tls'
    username: str | None
    password: str | None
    timeout: float = 45.0
    ssl_context: ssl.SSLContext | None = None     # tests only (isolated sink with its own certificate); production uses the system trust store


@dataclass
class RcptResult:
    outcome: str           # accepted | rejected | deferred
    code: str | None


@dataclass
class DataResult:
    kind: str              # ok | temp_fail | perm_fail | unknown
    code: str | None = None


class PreSendError(Exception):
    """Failure before DATA. ``permanent`` False = temporary (retry later). ``error_class`` is a short code, never a server reply."""

    def __init__(self, error_class: str, permanent: bool):
        super().__init__(error_class)
        self.error_class, self.permanent = error_class, permanent


@dataclass
class SmtpSession:
    settings: SmtpSettings
    _smtp: smtplib.SMTP | None = field(default=None, repr=False)

    def open(self) -> None:
        s = self.settings
        try:
            if s.security == "tls":
                self._smtp = smtplib.SMTP_SSL(s.host, s.port, timeout=s.timeout, context=s.ssl_context or ssl.create_default_context())
            else:
                self._smtp = smtplib.SMTP(s.host, s.port, timeout=s.timeout)
                self._smtp.ehlo()
                if s.security == "starttls":
                    self._smtp.starttls(context=s.ssl_context or ssl.create_default_context())
                    self._smtp.ehlo()
            if s.username:
                self._smtp.login(s.username, s.password or "")
        except smtplib.SMTPAuthenticationError:
            raise PreSendError("auth_failed", True) from None
        except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, socket.timeout, TimeoutError, OSError, ssl.SSLError):
            raise PreSendError("connect_failed", False) from None
        except smtplib.SMTPException:
            raise PreSendError("smtp_error", False) from None

    def rcpt(self, sender: str, recipients: list[str]) -> dict[str, RcptResult]:
        out: dict[str, RcptResult] = {}
        try:
            code, _ = self._smtp.mail(sender)
            if code >= 400:
                raise PreSendError("sender_refused", code >= 500)
            for addr in recipients:
                code, _ = self._smtp.rcpt(addr)
                out[addr] = RcptResult("accepted" if code < 300 else ("deferred" if code < 500 else "rejected"), str(code))
        except PreSendError:
            raise
        except (smtplib.SMTPServerDisconnected, socket.timeout, TimeoutError, OSError):
            raise PreSendError("connect_failed", False) from None
        except smtplib.SMTPException:
            raise PreSendError("smtp_error", False) from None
        return out

    def data(self, raw: bytes) -> DataResult:
        try:
            code, _ = self._smtp.data(raw)
            if code < 300:
                return DataResult("ok", str(code))
            return DataResult("temp_fail" if code < 500 else "perm_fail", str(code))
        except smtplib.SMTPDataError as exc:
            return DataResult("temp_fail" if exc.smtp_code < 500 else "perm_fail", str(exc.smtp_code))
        except Exception:     # timeout / disconnect after DATA began: the message may have left
            return DataResult("unknown")

    def close(self) -> None:
        try:
            if self._smtp is not None:
                self._smtp.quit()
        except Exception:
            pass
