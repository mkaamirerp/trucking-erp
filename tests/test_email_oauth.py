"""Company Email OAuth sending (owner 2026-12-14): sign-in state, provider requests, Gmail API / Graph sender, error mapping.

No network and no database. The providers are SIMULATED here with ``httpx.MockTransport`` (it checks what we send: scopes, redirect URI,
bearer token, body shape), so none of this proves a real Google or Microsoft account works; that needs the real-credentials check.
"""
from __future__ import annotations

import base64
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.core.config import settings
from app.middleware.tenant_context import _EMAIL_OAUTH_CALLBACK
from app.services.email_send import oauth
from app.services.email_send.oauth_transport import OAuthSession, make_session
from app.services.email_send.transport import PreSendError, SmtpSession


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(settings, "email_oauth_google_client_id", "g-client", raising=False)
    monkeypatch.setattr(settings, "email_oauth_google_client_secret", "g-secret", raising=False)
    monkeypatch.setattr(settings, "email_oauth_microsoft_client_id", "m-client", raising=False)
    monkeypatch.setattr(settings, "email_oauth_microsoft_client_secret", "m-secret", raising=False)
    monkeypatch.setattr(settings, "email_oauth_callback_base", None, raising=False)
    monkeypatch.setattr(settings, "base_domain", "truckerp.me", raising=False)
    oauth.clear_cache()


def client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def state(**kw):
    base = dict(tenant_id=1, slug="demo", user_id=9, provider="google", email="payroll@northline-freight.example", departments=["payroll"], is_master=False, mailbox_id=None)
    return oauth.make_state(**{**base, **kw})


# ------------------------------------------------------------------------------------------------------------- URLs and state
def test_callback_urls_are_the_two_fixed_platform_urls():
    assert oauth.callback_url("google") == "https://truckerp.me/api/v1/email/oauth/google/callback"
    assert oauth.callback_url("microsoft") == "https://truckerp.me/api/v1/email/oauth/microsoft/callback"


def test_state_round_trip_and_tamper_and_expiry_and_provider(monkeypatch):
    s = state()
    body = oauth.read_state(s, provider="google")
    assert (body["t"], body["s"], body["u"], body["e"], body["d"], body["m"], body["b"]) == (1, "demo", 9, "payroll@northline-freight.example", ["payroll"], False, None)
    assert oauth.tenant_from_state(s) == (1, "demo")
    with pytest.raises(oauth.OAuthError) as e:
        oauth.read_state(s, provider="microsoft")
    assert e.value.code == "invalid_state"
    raw, sig = s.rsplit(".", 1)
    forged = base64.urlsafe_b64encode(json.dumps({**json.loads(base64.urlsafe_b64decode(raw + "==")), "t": 2}).encode()).decode().rstrip("=") + "." + sig
    with pytest.raises(oauth.OAuthError):
        oauth.read_state(forged)
    assert oauth.tenant_from_state(forged) is None and oauth.tenant_from_state(None) is None and oauth.tenant_from_state("junk") is None
    monkeypatch.setattr(time, "time", lambda: 4_000_000_000)
    with pytest.raises(oauth.OAuthError) as e:
        oauth.read_state(s)
    assert e.value.code == "expired_state"


def test_authorize_urls_ask_for_send_permission_only():
    g = urlparse(oauth.authorize_url("google", "STATE", "a@b.example"))
    q = parse_qs(g.query)
    assert g.netloc == "accounts.google.com" and q["client_id"] == ["g-client"] and q["login_hint"] == ["a@b.example"] and q["state"] == ["STATE"]
    assert q["redirect_uri"] == ["https://truckerp.me/api/v1/email/oauth/google/callback"] and q["access_type"] == ["offline"]
    assert "gmail.send" in q["scope"][0] and "readonly" not in q["scope"][0] and "gmail.modify" not in q["scope"][0]
    m = urlparse(oauth.authorize_url("microsoft", "STATE", "a@b.example"))
    q = parse_qs(m.query)
    assert m.netloc == "login.microsoftonline.com" and m.path == "/common/oauth2/v2.0/authorize" and q["client_id"] == ["m-client"]
    assert q["redirect_uri"] == ["https://truckerp.me/api/v1/email/oauth/microsoft/callback"]
    scopes = q["scope"][0].split()
    assert "Mail.Send" in scopes and "offline_access" in scopes and not any(x.startswith("Mail.Read") or x.startswith("Mail.ReadWrite") for x in scopes)


def test_not_configured_provider_is_reported_and_refused(monkeypatch):
    monkeypatch.setattr(settings, "email_oauth_google_client_id", None, raising=False)
    monkeypatch.setattr(oauth, "_read_ssm", lambda p: None)
    oauth.clear_cache()
    assert oauth.availability() == {"google": False, "microsoft": True}
    with pytest.raises(oauth.OAuthError) as e:
        oauth.authorize_url("google", "S", "a@b.example")
    assert e.value.code == "not_configured"


def test_callback_path_matcher_only_matches_the_two_callbacks():
    for ok in ("/api/v1/email/oauth/google/callback", "/api/v1/email/oauth/microsoft/callback/"):
        assert _EMAIL_OAUTH_CALLBACK.match(ok)
    for bad in ("/api/v1/email/oauth/start", "/api/v1/email/oauth/yahoo/callback", "/api/v1/email/oauth/google/callback/x", "/api/v1/email/accounts"):
        assert not _EMAIL_OAUTH_CALLBACK.match(bad)


# ----------------------------------------------------------------------------------------------------------- code exchange
def test_exchange_code_sends_the_registered_redirect_and_returns_tokens():
    seen = {}

    def h(req):
        seen.update(parse_qs(req.content.decode()), url=str(req.url))
        return httpx.Response(200, json={"access_token": "AT", "refresh_token": "RT", "scope": "openid email https://www.googleapis.com/auth/gmail.send", "expires_in": 3599})
    tok = oauth.exchange_code("google", "CODE", client=client(h))
    assert tok["refresh_token"] == "RT" and seen["url"] == oauth.GOOGLE_TOKEN_URL
    assert seen["redirect_uri"] == ["https://truckerp.me/api/v1/email/oauth/google/callback"] and seen["code"] == ["CODE"] and seen["grant_type"] == ["authorization_code"]


@pytest.mark.parametrize("payload,code", [
    ({"access_token": "AT", "refresh_token": "RT", "scope": "openid email"}, "send_permission_not_granted"),     # person unticked the send permission
    ({"access_token": "AT", "scope": "https://www.googleapis.com/auth/gmail.send"}, "no_refresh_token"),
    ({"scope": "https://www.googleapis.com/auth/gmail.send"}, "code_exchange_failed"),
])
def test_exchange_code_failures(payload, code):
    with pytest.raises(oauth.OAuthError) as e:
        oauth.exchange_code("google", "C", client=client(lambda r: httpx.Response(200, json=payload)))
    assert e.value.code == code


def test_exchange_code_provider_error_never_leaks_the_body():
    with pytest.raises(oauth.OAuthError) as e:
        oauth.exchange_code("microsoft", "C", client=client(lambda r: httpx.Response(400, json={"error": "invalid_grant", "error_description": "SECRET-DETAIL"})))
    assert e.value.code == "code_exchange_failed" and "SECRET" not in str(e.value)


def test_exchange_code_microsoft_requires_mail_send_scope():
    ok = {"access_token": "AT", "refresh_token": "RT", "scope": "https://graph.microsoft.com/Mail.Send https://graph.microsoft.com/User.Read openid profile email"}
    assert oauth.exchange_code("microsoft", "C", client=client(lambda r: httpx.Response(200, json=ok)))["refresh_token"] == "RT"
    bad = {**ok, "scope": "https://graph.microsoft.com/User.Read openid"}
    with pytest.raises(oauth.OAuthError) as e:
        oauth.exchange_code("microsoft", "C", client=client(lambda r: httpx.Response(200, json=bad)))
    assert e.value.code == "send_permission_not_granted"


def test_sign_in_addresses():
    g = oauth.sign_in_addresses("google", "AT", client=client(lambda r: httpx.Response(200, json={"email": "Payroll@Northline-Freight.example", "email_verified": True})))
    assert g == {"payroll@northline-freight.example"}
    with pytest.raises(oauth.OAuthError):
        oauth.sign_in_addresses("google", "AT", client=client(lambda r: httpx.Response(200, json={"email": "x@y.example", "email_verified": False})))
    seen = {}

    def h(r):
        seen["auth"] = r.headers["authorization"]
        return httpx.Response(200, json={"mail": "Dispatch@Northline.example", "userPrincipalName": "dispatch@northline.onmicrosoft.com", "otherMails": ["ops@northline.example"]})
    ms = oauth.sign_in_addresses("microsoft", "AT", client=client(h))
    assert ms == {"dispatch@northline.example", "dispatch@northline.onmicrosoft.com", "ops@northline.example"} and seen["auth"] == "Bearer AT"


# ---------------------------------------------------------------------------------------------------------- refresh mapping
def test_refresh_returns_rotated_token_only_when_it_changed():
    assert oauth.refresh_access_token("microsoft", "RT1", client=client(lambda r: httpx.Response(200, json={"access_token": "A", "refresh_token": "RT2"}))) == ("A", "RT2")
    assert oauth.refresh_access_token("google", "RT1", client=client(lambda r: httpx.Response(200, json={"access_token": "A"}))) == ("A", None)
    assert oauth.refresh_access_token("microsoft", "RT1", client=client(lambda r: httpx.Response(200, json={"access_token": "A", "refresh_token": "RT1"}))) == ("A", None)


@pytest.mark.parametrize("status,body,cls,permanent", [
    (400, {"error": "invalid_grant"}, "reauthorization_required", True),
    (400, {"error": "interaction_required"}, "reauthorization_required", True),
    (401, {"error": "invalid_client"}, "oauth_not_configured", True),
    (500, {}, "oauth_failed", False),
    (429, {}, "oauth_failed", False),
])
def test_refresh_errors_map_to_permanent_or_temporary(status, body, cls, permanent):
    with pytest.raises(PreSendError) as e:
        oauth.refresh_access_token("google", "RT", client=client(lambda r: httpx.Response(status, json=body)))
    assert (e.value.error_class, e.value.permanent) == (cls, permanent)


def test_refresh_network_failure_is_temporary():
    def boom(r):
        raise httpx.ConnectError("down")
    with pytest.raises(PreSendError) as e:
        oauth.refresh_access_token("google", "RT", client=client(boom))
    assert (e.value.error_class, e.value.permanent) == ("connect_failed", False)


# ---------------------------------------------------------------------------------------------------------------- senders
RAW = b"From: Payroll <payroll@northline-freight.example>\r\nTo: maria.santos@example.org\r\nSubject: Hello\r\n\r\nBody\r\n"


def session(provider, handler, sender="payroll@northline-freight.example"):
    return OAuthSession(provider, "RT", sender, client=client(handler))


def test_gmail_send_shape_and_ok():
    calls = []

    def h(r):
        calls.append(r)
        if r.url == httpx.URL(oauth.GOOGLE_TOKEN_URL):
            return httpx.Response(200, json={"access_token": "AT"})
        assert str(r.url) == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send" and r.headers["authorization"] == "Bearer AT"
        assert base64.urlsafe_b64decode(json.loads(r.content)["raw"]) == RAW
        return httpx.Response(200, json={"id": "m1"})
    s = session("google", h)
    s.open()
    assert s.rcpt("payroll@northline-freight.example", ["a@x.example"])["a@x.example"].outcome == "accepted"
    assert s.data(RAW).kind == "ok" and len(calls) == 2


def test_graph_send_shape_and_ok():
    def h(r):
        if "token" in str(r.url):
            return httpx.Response(200, json={"access_token": "AT"})
        assert str(r.url) == "https://graph.microsoft.com/v1.0/me/sendMail" and r.headers["content-type"] == "text/plain"
        assert base64.b64decode(r.content) == RAW
        return httpx.Response(202)
    s = session("microsoft", h)
    s.open()
    assert s.data(RAW).kind == "ok"


def test_sender_must_be_the_connected_address():
    s = session("google", lambda r: httpx.Response(200, json={"access_token": "AT"}))
    with pytest.raises(PreSendError) as e:
        s.rcpt("someone.else@northline-freight.example", ["a@x.example"])
    assert (e.value.error_class, e.value.permanent) == ("sender_refused", True)
    assert s.rcpt("PAYROLL@northline-freight.example", ["a@x.example"])        # case-insensitive


@pytest.mark.parametrize("status,kind", [(400, "perm_fail"), (401, "perm_fail"), (403, "perm_fail"), (404, "perm_fail"), (429, "temp_fail"), (500, "temp_fail"), (503, "temp_fail")])
def test_send_status_mapping(status, kind):
    def h(r):
        return httpx.Response(200, json={"access_token": "AT"}) if r.url == httpx.URL(oauth.GOOGLE_TOKEN_URL) else httpx.Response(status, json={"error": {"message": "x"}})
    s = session("google", h)
    s.open()
    assert s.data(RAW).kind == kind


def test_send_transport_failures_distinguish_not_sent_from_maybe_sent():
    def h(exc):
        def f(r):
            if r.url == httpx.URL(oauth.GOOGLE_TOKEN_URL):
                return httpx.Response(200, json={"access_token": "AT"})
            raise exc
        return f
    a = session("google", h(httpx.ConnectError("refused")))
    a.open()
    assert a.data(RAW).kind == "temp_fail"                  # the request never left: safe to retry
    b = session("google", h(httpx.ReadTimeout("slow")))
    b.open()
    assert b.data(RAW).kind == "unknown"                    # may have been delivered: never resent automatically


def test_open_failure_for_revoked_sign_in_is_permanent():
    s = session("google", lambda r: httpx.Response(400, json={"error": "invalid_grant"}))
    with pytest.raises(PreSendError) as e:
        s.open()
    assert (e.value.error_class, e.value.permanent) == ("reauthorization_required", True)


def test_rotated_refresh_token_is_exposed():
    s = session("microsoft", lambda r: httpx.Response(200, json={"access_token": "A", "refresh_token": "RT-NEW"}))
    s.open()
    assert s.new_refresh_token == "RT-NEW"


def test_make_session_picks_the_transport():
    smtp_cfg = dict(transport="smtp", host="smtp.example", port=587, security="starttls", username="u", sender_address="u@example.org")
    assert isinstance(make_session(smtp_cfg, {"password": "p"}, timeout=5), SmtpSession)
    g = make_session(dict(transport="gmail_api", sender_address="u@example.org"), {"refresh_token": "RT"}, timeout=5)
    m = make_session(dict(transport="graph", sender_address="u@example.org"), {"refresh_token": "RT"}, timeout=5)
    assert (g.provider, m.provider) == ("google", "microsoft")
    with pytest.raises(PreSendError):
        make_session(dict(transport="graph", sender_address="u@example.org"), {"password": "p"}, timeout=5)   # wrong secret kind: never guess
    with pytest.raises(PreSendError):
        make_session(dict(transport="imap", sender_address="u@example.org"), {"refresh_token": "RT"}, timeout=5)
