"""OAuth 2.0 sign-in and token handling for company mailbox SENDING (owner instruction 2026-12-14).

Completely separate from the inbound OAuth code (gmail_oauth.py, microsoft_oauth.py): its own client registrations, its own
callback URLs, SEND scopes only (no mailbox read access is ever requested). Gmail API and Microsoft Graph are used for sending.

* App credentials (client id / secret) are read at run time from SSM ``/truckerp/<EMAIL_SSM_ENV>/email-oauth/<provider>/client_id``
  and ``client_secret`` (Demo: ``/truckerp/demo/email-oauth/...``). Never logged, never returned.
* The sign-in ``state`` is signed (HMAC) and carries the company, the signed-in person and what to do, and expires after 10 minutes.
* The per-mailbox refresh token goes to the tenant credential store, exactly like a password.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import logging
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from .transport import PreSendError

log = logging.getLogger("email_send.oauth")
GOOGLE, MICROSOFT = "google", "microsoft"
PROVIDERS = (GOOGLE, MICROSOFT)
SCOPES = {
    GOOGLE: "openid email https://www.googleapis.com/auth/gmail.send",
    MICROSOFT: "offline_access openid email profile User.Read Mail.Send",
}
_REQUIRED_SCOPE = {GOOGLE: "gmail.send", MICROSOFT: "mail.send"}
STATE_TTL_SECONDS = 600
HTTP_TIMEOUT = 20.0

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GRAPH_ME_URL = "https://graph.microsoft.com/v1.0/me?$select=mail,userPrincipalName,otherMails"


class OAuthError(Exception):
    """``code`` is a short machine code shown to the page; the message never contains a token or a provider response body."""

    def __init__(self, code: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class AppCredentials:
    client_id: str
    client_secret: str
    authority: str = "common"


# ---------------------------------------------------------------------------------------------------------- app credentials
_cache: dict[str, tuple[float, AppCredentials | None]] = {}
_CACHE_SECONDS = 60.0


def _ssm_env() -> str:
    return (os.environ.get("EMAIL_SSM_ENV") or os.environ.get("SSM_ENV") or "").strip().lower()


def _read_ssm(provider: str) -> AppCredentials | None:
    env = _ssm_env()
    if not env or "/" in env:
        return None
    try:
        import boto3
        ssm = boto3.client("ssm", region_name=settings.aws_region)
        base = f"/truckerp/{env}/email-oauth/{provider}/"
        vals = {}
        for key in ("client_id", "client_secret"):
            vals[key] = ssm.get_parameter(Name=base + key, WithDecryption=True)["Parameter"]["Value"].strip()
        if not vals["client_id"] or not vals["client_secret"]:
            return None
        authority = "common"
        if provider == MICROSOFT:
            try:
                authority = ssm.get_parameter(Name=base + "authority")["Parameter"]["Value"].strip() or "common"
            except Exception:
                authority = settings.email_oauth_microsoft_authority or "common"
        return AppCredentials(vals["client_id"], vals["client_secret"], authority)
    except Exception:
        return None


def app_credentials(provider: str) -> AppCredentials | None:
    """None when this provider is not configured on this server (the page then hides its sign-in button)."""
    if provider not in PROVIDERS:
        return None
    cid = getattr(settings, f"email_oauth_{provider}_client_id", None)
    sec = getattr(settings, f"email_oauth_{provider}_client_secret", None)
    if cid and sec:
        return AppCredentials(cid, sec, settings.email_oauth_microsoft_authority or "common")
    now = time.monotonic()
    hit = _cache.get(provider)
    if hit and now - hit[0] < _CACHE_SECONDS:
        return hit[1]
    creds = _read_ssm(provider)
    _cache[provider] = (now, creds)
    return creds


def availability() -> dict[str, bool]:
    return {p: app_credentials(p) is not None for p in PROVIDERS}


def clear_cache() -> None:
    _cache.clear()


# --------------------------------------------------------------------------------------------------------------------- URLs
def callback_url(provider: str) -> str:
    """The exact redirect URI to register at the provider (one fixed URL per provider; the company travels in the signed state)."""
    base = (settings.email_oauth_callback_base or f"https://{settings.base_domain or 'truckerp.me'}").rstrip("/")
    return f"{base}/api/v1/email/oauth/{provider}/callback"


def return_url(slug: str, **params: str) -> str:
    base = settings.base_domain or "truckerp.me"
    q = urlencode({k: v for k, v in params.items() if v})
    return f"https://{slug}.{base}/admin/settings/company-email" + (f"?{q}" if q else "")


# -------------------------------------------------------------------------------------------------------------------- state
def _state_key() -> bytes:
    return hmac.new(settings.jwt_secret.encode(), b"company-email-oauth-state-v1", hashlib.sha256).digest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_state(*, tenant_id: int, slug: str, user_id: int, provider: str, email: str, departments: list[str], is_master: bool, mailbox_id: int | None) -> str:
    body = {"t": int(tenant_id), "s": slug, "u": int(user_id), "p": provider, "e": email, "d": departments, "m": bool(is_master), "b": mailbox_id,
            "x": int(time.time()) + STATE_TTL_SECONDS, "n": secrets.token_urlsafe(8)}
    raw = _b64(json.dumps(body, separators=(",", ":")).encode())
    return f"{raw}.{_b64(hmac.new(_state_key(), raw.encode(), hashlib.sha256).digest())}"


def read_state(state: str | None, *, provider: str | None = None) -> dict:
    """Verified state as a dict, or OAuthError('invalid_state' | 'expired_state')."""
    try:
        raw, sig = (state or "").rsplit(".", 1)
        if not hmac.compare_digest(sig, _b64(hmac.new(_state_key(), raw.encode(), hashlib.sha256).digest())):
            raise ValueError
        body = json.loads(_unb64(raw))
        body["t"], body["u"]
    except Exception:
        raise OAuthError("invalid_state") from None
    if int(body["x"]) < time.time():
        raise OAuthError("expired_state")
    if provider and body.get("p") != provider:
        raise OAuthError("invalid_state")
    return body


def tenant_from_state(state: str | None) -> tuple[int, str] | None:
    """For the tenant middleware only: the (tenant id, slug) of a valid, unexpired state."""
    try:
        b = read_state(state)
        return int(b["t"]), str(b["s"])
    except OAuthError:
        return None


def authorize_url(provider: str, state: str, login_hint: str) -> str:
    app = app_credentials(provider)
    if app is None:
        raise OAuthError("not_configured")
    q = {"client_id": app.client_id, "redirect_uri": callback_url(provider), "response_type": "code", "scope": SCOPES[provider], "state": state, "login_hint": login_hint}
    if provider == GOOGLE:
        q.update({"access_type": "offline", "prompt": "consent", "include_granted_scopes": "false"})
        return f"{GOOGLE_AUTH_URL}?{urlencode(q)}"
    q["response_mode"] = "query"
    return f"https://login.microsoftonline.com/{app.authority}/oauth2/v2.0/authorize?{urlencode(q)}"


# ------------------------------------------------------------------------------------------------------------- token calls
def _token_url(provider: str, app: AppCredentials) -> str:
    return GOOGLE_TOKEN_URL if provider == GOOGLE else f"https://login.microsoftonline.com/{app.authority}/oauth2/v2.0/token"


def _client(client: httpx.Client | None):
    return client or httpx.Client(timeout=HTTP_TIMEOUT)


def exchange_code(provider: str, code: str, *, client: httpx.Client | None = None) -> dict:
    """Authorization code -> tokens. Raises OAuthError; never includes a provider body in the message."""
    app = app_credentials(provider)
    if app is None:
        raise OAuthError("not_configured")
    data = {"grant_type": "authorization_code", "code": code, "redirect_uri": callback_url(provider), "client_id": app.client_id, "client_secret": app.client_secret}
    if provider == MICROSOFT:
        data["scope"] = SCOPES[MICROSOFT]
    try:
        r = _client(client).post(_token_url(provider, app), data=data)
    except httpx.HTTPError:
        raise OAuthError("provider_unreachable") from None
    if r.status_code != 200:
        try:
            why = str((r.json() or {}).get("error"))[:60]          # the short error name only (e.g. invalid_client); never the description, a code or a token
        except Exception:
            why = "unreadable"
        log.warning("oauth code exchange refused provider=%s status=%s error=%s", provider, r.status_code, why)
        raise OAuthError("code_exchange_failed")
    tok = r.json()
    if not tok.get("access_token"):
        raise OAuthError("code_exchange_failed")
    if _REQUIRED_SCOPE[provider] not in (tok.get("scope") or "").lower():
        raise OAuthError("send_permission_not_granted")
    if not tok.get("refresh_token"):
        raise OAuthError("no_refresh_token")
    return tok


def sign_in_addresses(provider: str, access_token: str, *, client: httpx.Client | None = None) -> set[str]:
    """The addresses the signed-in account owns (lower case). The page requires the typed address to be one of them."""
    h = {"Authorization": f"Bearer {access_token}"}
    try:
        if provider == GOOGLE:
            r = _client(client).get(GOOGLE_USERINFO_URL, headers=h)
            if r.status_code != 200:
                raise OAuthError("identity_failed")
            j = r.json()
            if j.get("email_verified") is False:
                raise OAuthError("identity_failed")
            return {str(j["email"]).lower()} if j.get("email") else set()
        r = _client(client).get(GRAPH_ME_URL, headers=h)
    except httpx.HTTPError:
        raise OAuthError("provider_unreachable") from None
    if r.status_code != 200:
        raise OAuthError("identity_failed")
    j = r.json()
    return {str(a).lower() for a in [j.get("mail"), j.get("userPrincipalName"), *(j.get("otherMails") or [])] if a}


def refresh_access_token(provider: str, refresh_token: str, *, client: httpx.Client | None = None) -> tuple[str, str | None]:
    """Refresh token -> (access token, rotated refresh token or None). Raises PreSendError (never carries a token or provider body)."""
    app = app_credentials(provider)
    if app is None:
        raise PreSendError("oauth_not_configured", False)
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token, "client_id": app.client_id, "client_secret": app.client_secret}
    if provider == MICROSOFT:
        data["scope"] = SCOPES[MICROSOFT]
    try:
        r = _client(client).post(_token_url(provider, app), data=data)
    except httpx.HTTPError:
        raise PreSendError("connect_failed", False) from None
    if r.status_code == 200:
        j = r.json()
        if not j.get("access_token"):
            raise PreSendError("oauth_failed", False)
        new = j.get("refresh_token")
        return j["access_token"], (new if new and new != refresh_token else None)
    try:
        err = (r.json() or {}).get("error")
    except Exception:
        err = None
    if err in ("invalid_grant", "interaction_required", "consent_required"):
        raise PreSendError("reauthorization_required", True)      # revoked, expired or password changed: a person must sign in again
    if err in ("invalid_client", "unauthorized_client"):
        raise PreSendError("oauth_not_configured", True)
    raise PreSendError("oauth_failed", r.status_code < 500 and r.status_code != 429)
