"""Gmail API and Microsoft Graph senders with the same three phases as SmtpSession (open / rcpt / data), so the worker, the test
message and the activation test use one code path. Blocking calls (the worker runs them in an executor).

Differences from SMTP, by design:
* ``rcpt`` cannot pre-check recipients (neither API offers it): every recipient is reported accepted at this stage; the provider's
  answer to ``data`` decides. The sender must be the connected address.
* A rotated refresh token (Microsoft) is exposed as ``new_refresh_token``; the caller stores it (oauth.persist_rotation).
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field

import httpx

from . import oauth
from .transport import DataResult, PreSendError, RcptResult, SmtpSession, SmtpSettings

GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
GRAPH_SEND_URL = "https://graph.microsoft.com/v1.0/me/sendMail"


@dataclass
class OAuthSession:
    provider: str
    refresh_token: str
    sender_address: str
    timeout: float = 30.0
    client: httpx.Client | None = None
    new_refresh_token: str | None = None
    _access: str | None = field(default=None, repr=False)

    def _http(self) -> httpx.Client:
        if self.client is None:
            self.client = httpx.Client(timeout=self.timeout)
        return self.client

    def open(self) -> None:
        self._access, self.new_refresh_token = oauth.refresh_access_token(self.provider, self.refresh_token, client=self._http())

    def rcpt(self, sender: str, recipients: list[str]) -> dict[str, RcptResult]:
        if sender.lower() != self.sender_address.lower():
            raise PreSendError("sender_refused", True)
        return {a: RcptResult("accepted", None) for a in recipients}

    def data(self, raw: bytes) -> DataResult:
        h = {"Authorization": f"Bearer {self._access}"}
        try:
            if self.provider == oauth.GOOGLE:
                r = self._http().post(GMAIL_SEND_URL, headers=h, json={"raw": base64.urlsafe_b64encode(raw).decode()})
                ok = r.status_code == 200
            else:
                r = self._http().post(GRAPH_SEND_URL, headers={**h, "Content-Type": "text/plain"}, content=base64.b64encode(raw))
                ok = r.status_code == 202
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            return DataResult("temp_fail", "connect")             # the request never left: safe to retry
        except Exception:                                           # read timeout / dropped after sending: the message may have left
            return DataResult("unknown")
        if ok:
            return DataResult("ok", str(r.status_code))
        code = str(r.status_code)
        if r.status_code == 429 or r.status_code >= 500:
            return DataResult("temp_fail", code)
        return DataResult("perm_fail", code)                        # 400/401/403/404: not retried automatically; a person fixes the account

    def close(self) -> None:
        try:
            if self.client is not None:
                self.client.close()
        except Exception:
            pass


def make_session(cfg: dict, secret: dict, *, timeout: float, smtp_factory=SmtpSession, oauth_factory=OAuthSession):
    """``cfg``: transport, host, port, security, username, sender_address from the active (or candidate) config row."""
    t = cfg["transport"]
    if t == "smtp":
        return smtp_factory(SmtpSettings(cfg["host"], cfg["port"], cfg["security"], cfg["username"], secret.get("password"), timeout=timeout))
    provider = oauth.GOOGLE if t == "gmail_api" else oauth.MICROSOFT if t == "graph" else None
    if provider is None or not secret.get("refresh_token"):
        raise PreSendError("credential_unavailable", True)
    return oauth_factory(provider, secret["refresh_token"], cfg["sender_address"], timeout=timeout)
