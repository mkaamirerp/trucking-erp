"""Signup "draft until OTP, commit at OTP" (TODO.md, LOCKED): nothing is written until the OTP step.

Token tests need no database. HTTP tests need DATABASE_URL (platform DB): they count rows before/after.
"""
from __future__ import annotations

import contextlib
import os
import uuid
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import jwt
import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.utils.jwt_auth import TokenType, create_access_token, decode_token
from app.utils.signup_tokens import (
    COOKIE_DRAFT,
    PURPOSE_CONTINUE,
    PURPOSE_DRAFT,
    PURPOSE_INTAKE,
    SignupTokenError,
    decode_signup_token,
    encode_signup_token,
)
from tests.support.signup_flow import (
    continue_cookie,
    cookie_from_response,
    intake_fields,
    intake_token,
    signup_body,
)

def _db_unreachable() -> bool:
    """True when DATABASE_URL is unset or its host does not resolve (e.g. a docker-only hostname on the host)."""
    import socket
    from urllib.parse import urlparse

    raw = os.environ.get("DATABASE_URL")
    if not raw:
        return True
    try:
        socket.getaddrinfo(urlparse(raw).hostname, None)
        return False
    except Exception:
        return True


SKIP_NO_DB = _db_unreachable()


# ── tokens (no DB) ─────────────────────────────────────────────────────────────


def test_wi_token_is_rejected_as_a_login_token():
    for purpose in (PURPOSE_INTAKE, PURPOSE_CONTINUE, PURPOSE_DRAFT):
        tok = encode_signup_token(purpose, {"email": "a@b.co"}, timedelta(minutes=5))
        with pytest.raises(HTTPException) as ei:
            decode_token(tok)  # login decode, signed with the plain JWT secret
        assert ei.value.status_code == 401
        with pytest.raises(HTTPException):
            decode_token(tok, expected_type=TokenType.ACCESS)


def test_login_token_is_rejected_as_a_wi_token():
    access = create_access_token(user_id=1, tenant_id=1, tenant_slug="x", roles=[], sv=1)
    for purpose in (PURPOSE_INTAKE, PURPOSE_CONTINUE, PURPOSE_DRAFT):
        with pytest.raises(SignupTokenError):
            decode_signup_token(access, purpose)


def test_wi_token_purpose_is_enforced_expiry_and_tamper():
    tok = encode_signup_token(PURPOSE_INTAKE, {"email": "a@b.co"}, timedelta(hours=1))
    assert decode_signup_token(tok, PURPOSE_INTAKE)["email"] == "a@b.co"
    with pytest.raises(SignupTokenError):
        decode_signup_token(tok, PURPOSE_DRAFT)  # right signature, wrong purpose
    with pytest.raises(SignupTokenError):
        decode_signup_token(tok[:-3] + ("AAA" if not tok.endswith("AAA") else "BBB"), PURPOSE_INTAKE)  # tampered
    with pytest.raises(SignupTokenError):
        decode_signup_token(encode_signup_token(PURPOSE_INTAKE, {}, timedelta(seconds=-5)), PURPOSE_INTAKE)  # expired
    with pytest.raises(SignupTokenError):
        decode_signup_token(None, PURPOSE_INTAKE)
    # signed with the plain JWT secret (not the derived key) must fail even with a matching purpose claim
    from app.core.config import settings

    forged = jwt.encode(
        {"purpose": PURPOSE_INTAKE, "exp": 4102444800}, settings.jwt_secret, algorithm="HS256"
    )
    with pytest.raises(SignupTokenError):
        decode_signup_token(forged, PURPOSE_INTAKE)


def test_ttls_match_the_locked_rule():
    from app.utils.signup_tokens import TTL_CONTINUE, TTL_DRAFT, TTL_INTAKE

    assert TTL_INTAKE == timedelta(hours=24)
    assert TTL_CONTINUE == timedelta(hours=2)
    assert TTL_DRAFT == timedelta(minutes=15)



# ── HTTP with a fake DB session (always run): proves what is, and is not, written ─────────


class _FakeDB:
    """Records writes. add()/commit() are the only ways a row could be persisted."""

    def __init__(self, scalar_value=None):
        self.added: list = []
        self.executed: list = []
        self.commits = 0
        self.scalar_value = scalar_value

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, stmt, *a, **k):
        self.executed.append(stmt)
        from unittest.mock import MagicMock

        return MagicMock()

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        pass

    async def flush(self):
        pass

    async def refresh(self, *a, **k):
        pass

    async def scalar(self, *a, **k):
        return self.scalar_value

    async def scalars(self, *a, **k):
        from unittest.mock import MagicMock

        return MagicMock(all=lambda: [])


@contextlib.contextmanager
def _fake_api(fake: _FakeDB, *, owner_outcome: str = "none", slug_available: bool = True, otp: str = "612088"):
    from fastapi.testclient import TestClient

    from app.core.database import get_db
    from app.main import app
    from app.utils import rate_limit

    async def _override():
        yield fake

    app.dependency_overrides[get_db] = _override
    try:
        with contextlib.ExitStack() as st:
            sent = st.enter_context(
                patch("app.routers.workspace_intake.send_workspace_intake_continue_email", new_callable=AsyncMock)
            )
            st.enter_context(patch("app.routers.workspace_intake.workspace_intake_owner_check", new=AsyncMock(
                return_value={"outcome": owner_outcome, "login_urls": []})))
            st.enter_context(patch("app.routers.public_signup.workspace_intake_email_check", new=AsyncMock(return_value=owner_outcome)))
            st.enter_context(patch("app.routers.public_signup.is_slug_available", new=AsyncMock(return_value=slug_available)))
            st.enter_context(patch("app.routers.public_signup.send_otp_email", new_callable=AsyncMock))
            st.enter_context(patch("app.routers.public_signup.send_signup_failure_alert", new_callable=AsyncMock))
            st.enter_context(patch("app.routers.public_signup.generate_otp", return_value=otp))
            for lim in (
                rate_limit.verify_otp_per_ip,
                rate_limit.resend_otp_per_ip,
                rate_limit.workspace_intake_submit_per_ip,
                rate_limit.workspace_intake_consume_per_ip,
            ):
                st.enter_context(patch.object(lim, "allow", return_value=True))
            yield TestClient(app, base_url="http://truckerp.me"), sent
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_intake_and_consume_write_nothing_and_session_reads_the_cookie():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    fake = _FakeDB()
    with _fake_api(fake) as (c, sent):
        r = c.post(
            "/api/v1/public/workspace-intake",
            json={
                "first_name": "Ann",
                "last_name": "Owner",
                "email": email,
                "confirm_email": email,
                "phone_number": "+1 555 0100",
                "company_name": "Ann Freight Inc",
                "selected_package_code": "FREE_TRIAL",
            },
        )
        assert r.status_code == 200, r.text
        token = sent.await_args.kwargs["continue_url"].split("intake_token=", 1)[1]
        claims = decode_signup_token(token, PURPOSE_INTAKE)
        assert claims["email"] == email and claims["first_name"] == "Ann" and "password" not in claims
        assert claims["company_name"] == "Ann Freight Inc"

        resp = c.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token})
        assert resp.status_code == 200, resp.text
        assert resp.json()["email"] == email and resp.json()["company_name"] == "Ann Freight Inc"
        cont = cookie_from_response(resp, WORKSPACE_INTAKE_COOKIE_NAME)
        assert cont and decode_signup_token(cont, PURPOSE_CONTINUE)["email"] == email
        # link is reusable until it expires
        assert c.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token}).status_code == 200
        s = c.get(
            "/api/v1/public/workspace-intake/session",
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"},
        )
        assert s.status_code == 200 and s.json()["email"] == email and s.json()["company_name"] == "Ann Freight Inc"
        c.cookies.clear()  # the client jar kept the cookie set by consume
        assert c.get("/api/v1/public/workspace-intake/session").status_code == 401
        # tampered / wrong-purpose links are refused
        assert c.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token + "x"}).status_code == 400
        assert c.post("/api/v1/public/workspace-intake/consume", json={"intake_token": cont}).status_code == 400
    assert fake.added == [] and fake.executed == [] and fake.commits == 0  # intake + consume wrote nothing


def test_signup_requires_valid_continuation_cookie():
    fake = _FakeDB()
    email, slug = "wi_x@example.com", "wislugx1"
    with _fake_api(fake) as (c, _sent):
        assert c.post("/api/v1/public/signup", json=signup_body(slug, email)).status_code == 403
        for cookie in (continue_cookie("someone@else.com"), "junk", encode_signup_token(PURPOSE_INTAKE, intake_fields(email), timedelta(hours=1))):
            r = c.post(
                "/api/v1/public/signup",
                json=signup_body(slug, email),
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cookie}"},
            )
            assert r.status_code == 403, cookie
    assert fake.added == [] and fake.commits == 0


def test_signup_writes_only_one_otp_row_and_no_draft_or_password():
    from app.models.platform import OTPPurpose, PlatformOTPToken

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    fake = _FakeDB()
    with _fake_api(fake) as (c, _sent):
        r = c.post(
            "/api/v1/public/signup",
            json={**signup_body(slug, email), "password": "must-not-be-kept-123"},  # even if a client still sends one
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
    assert r.status_code == 201, r.text
    assert r.json().get("signup_id") is None
    # the ONLY object added to the session is one OTP row, not linked to any draft
    assert len(fake.added) == 1 and isinstance(fake.added[0], PlatformOTPToken)
    row = fake.added[0]
    assert row.purpose == OTPPurpose.SIGNUP_EMAIL_VERIFY.value and row.email == email
    assert row.onboarding_payload_id is None and row.user_id is None
    assert fake.commits == 1
    assert len(fake.executed) == 1  # the delete of this email's old pending signup OTP rows
    assert "DELETE" in str(fake.executed[0]).upper() and "platform_otp_tokens" in str(fake.executed[0])

    draft = cookie_from_response(r, COOKIE_DRAFT)
    claims = decode_signup_token(draft, PURPOSE_DRAFT)
    assert claims["email"] == email and claims["workspace_slug"] == slug and claims["company_name"] == "Flow Test Inc"
    assert "company_legal_name" not in claims  # the draft carries the owner (incl. owner address) + intake company name
    assert claims["address"]["city"] == "Brampton" and len(fake.added) == 1  # address only in the cookie
    assert "password" not in claims and "password_hash" not in claims and "must-not-be-kept" not in draft
    set_cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith(f"{COOKIE_DRAFT}="))
    assert "HttpOnly" in set_cookie and "Secure" in set_cookie
    assert "samesite=lax" in set_cookie.lower() and "Max-Age=900" in set_cookie


def test_verify_otp_without_valid_draft_is_400_and_creates_nothing():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    body = {"email": email, "otp": "612088", "password": "password123456", "confirm_password": "password123456"}
    fake = _FakeDB()
    with _fake_api(fake) as (c, _sent), patch("app.routers.public_signup.check_resend_otp_identity_limit"):
        r = c.post(
            "/api/v1/public/signup",
            json=signup_body(slug, email),
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
        draft = cookie_from_response(r, COOKIE_DRAFT)
        added_after_signup = len(fake.added)
        tampered = draft[:-3] + ("AAA" if not draft.endswith("AAA") else "BBB")
        wrong_email = encode_signup_token(PURPOSE_DRAFT, {"email": "x@y.co", "workspace_slug": slug}, timedelta(minutes=5))
        expired = encode_signup_token(PURPOSE_DRAFT, {"email": email, "workspace_slug": slug}, timedelta(seconds=-5))
        for cookie in (None, "garbage", tampered, wrong_email, expired, continue_cookie(email)):
            headers = {"Cookie": f"{COOKIE_DRAFT}={cookie}"} if cookie else {}
            v = c.post("/api/v1/public/verify-otp", json=body, headers=headers)
            assert v.status_code == 400, (cookie, v.text)
            assert v.json()["detail"] == "Your signup session expired. Please start again."
            rr = c.post("/api/v1/public/resend-otp", json={"email": email}, headers=headers)
            assert rr.status_code == 400, (cookie, rr.text)
            assert rr.json()["detail"] == "Your signup session expired. Please start again."
            st = c.get("/api/v1/public/signup/draft", headers=headers)
            # a validly signed draft for ANOTHER email is still a valid draft cookie; every other case is inactive
            assert st.status_code == 200 and st.json()["active"] is (cookie == wrong_email), (cookie, st.text)
        ok = c.get("/api/v1/public/signup/draft", headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
        assert ok.status_code == 200 and ok.json() == {"active": True, "email": email, "workspace_slug": slug}
        assert ok.headers.get("cache-control") == "no-store"
        resent = c.post("/api/v1/public/resend-otp", json={"email": email}, headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
        assert resent.status_code == 200 and resent.json()["ok"] is True
        mismatch = c.post(
            "/api/v1/public/verify-otp",
            json={**body, "confirm_password": "different-password-1"},
            headers={"Cookie": f"{COOKIE_DRAFT}={draft}"},
        )
        assert mismatch.status_code == 400 and "match" in mismatch.json()["detail"]
        short = c.post(
            "/api/v1/public/verify-otp",
            json={**body, "password": "short", "confirm_password": "short"},
            headers={"Cookie": f"{COOKIE_DRAFT}={draft}"},
        )
        assert short.status_code == 422  # min 12, same as before
    assert len(fake.added) == added_after_signup + 1  # only OTP rows: the signup's, plus the one valid resend
    assert fake.commits == 2  # the signup's OTP commit and the valid resend


def test_slug_taken_at_commit_is_409_nothing_created_and_otp_not_consumed():
    from types import SimpleNamespace
    from datetime import datetime, timezone

    from app.utils.otp import hash_otp

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    otp_row = SimpleNamespace(
        consumed_at=None,
        superseded_at=None,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        otp_hash=hash_otp("612088"),
        user_id=None,
    )
    fake = _FakeDB(scalar_value=otp_row)
    draft = encode_signup_token(
        PURPOSE_DRAFT,
        {
            "email": email,
            "workspace_slug": slug,
            "first_name": "Flow",
            "last_name": "Test",
            "mobile_phone": "+15551234567",
            "work_phone": None,
            "company_name": "Flow Test Inc",
            "address": {"street": "12 Owner Lane", "city": "Brampton", "region": "ON", "postal_code": "L6Y 1A1", "country": "CA"},
        },
        timedelta(minutes=5),
    )
    body = {"email": email, "otp": "612088", "password": "password123456", "confirm_password": "password123456"}
    with _fake_api(fake, slug_available=False) as (c, _sent):
        with patch("app.routers.public_signup.provision_new_company", new_callable=AsyncMock) as prov:
            v = c.post("/api/v1/public/verify-otp", json=body, headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
    assert v.status_code == 409, v.text
    assert "another web address" in v.json()["detail"]
    prov.assert_not_awaited()
    assert fake.added == [] and fake.commits == 0
    assert otp_row.consumed_at is None and otp_row.user_id is None
    assert "access_token" not in v.cookies
    assert decode_signup_token(draft, PURPOSE_DRAFT)["workspace_slug"] == slug  # draft cookie is still good (not cleared)
    assert not any(h.startswith(f"{COOKIE_DRAFT}=") for h in v.headers.get_list("set-cookie"))


def test_cancel_signup_clears_cookies_and_deletes_only_pending_otp_rows():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    fake = _FakeDB()
    with _fake_api(fake) as (c, _sent):
        r = c.post("/api/v1/public/cancel-signup", headers={"Cookie": f"{COOKIE_DRAFT}={encode_signup_token(PURPOSE_DRAFT, {'email': email}, timedelta(minutes=5))}"})
    assert r.status_code == 200
    names = [h.split("=", 1)[0] for h in r.headers.get_list("set-cookie")]
    assert COOKIE_DRAFT in names and WORKSPACE_INTAKE_COOKIE_NAME in names
    sql = [str(x) for x in fake.executed]
    assert len(sql) == 2 and sum("consumed_at IS NULL" in q for q in sql) == 1      # the pending-code delete + the expired-revocation sweep
    assert any(q.startswith("DELETE FROM signup_attempt_revocations") for q in sql)
    assert fake.added == []                                                          # this draft has no attempt id (issued before 2026-12-14): nothing to record


# ── HTTP / DB ──────────────────────────────────────────────────────────────────


def _client() -> AsyncClient:
    from app.main import app

    return AsyncClient(transport=ASGITransport(app=app), base_url="http://truckerp.me")


async def _count(model, *where) -> int:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        q = select(func.count()).select_from(model)
        for w in where:
            q = q.where(w)
        return int(await db.scalar(q) or 0)


@contextlib.contextmanager
def _mail_and_limits(otp: str = "612088"):
    from app.utils import rate_limit

    with contextlib.ExitStack() as st:
        sent_intake = st.enter_context(
            patch("app.routers.workspace_intake.send_workspace_intake_continue_email", new_callable=AsyncMock)
        )
        st.enter_context(patch("app.routers.public_signup.send_otp_email", new_callable=AsyncMock))
        st.enter_context(patch("app.routers.public_signup.send_signup_failure_alert", new_callable=AsyncMock))
        st.enter_context(patch("app.routers.public_signup.generate_otp", return_value=otp))
        for lim in (
            rate_limit.verify_otp_per_ip,
            rate_limit.resend_otp_per_ip,
            rate_limit.workspace_intake_submit_per_ip,
            rate_limit.workspace_intake_consume_per_ip,
        ):
            st.enter_context(patch.object(lim, "allow", return_value=True))
        yield sent_intake


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_db_intake_and_consume_row_counts_unchanged():
    from app.models.platform import PlatformOnboardingPayload, PlatformOTPToken, PlatformWorkspaceIntakeRequest

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    before = (
        await _count(PlatformWorkspaceIntakeRequest),
        await _count(PlatformOnboardingPayload),
        await _count(PlatformOTPToken),
    )
    async with _client() as ac:
        with _mail_and_limits() as sent:
            r = await ac.post(
                "/api/v1/public/workspace-intake",
                json={
                    "first_name": "Ann",
                    "last_name": "Owner",
                    "email": email,
                    "confirm_email": email,
                    "phone_number": "+1 555 0100",
                    "company_name": "Ann Freight Inc",
                    "selected_package_code": "FREE_TRIAL",
                },
            )
            assert r.status_code == 200, r.text
            url = sent.await_args.kwargs["continue_url"]
            token = url.split("intake_token=", 1)[1]
            claims = decode_signup_token(token, PURPOSE_INTAKE)
            assert claims["email"] == email and claims["first_name"] == "Ann"
            assert "password" not in claims

            c = await ac.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token})
            assert c.status_code == 200, c.text
            assert c.json()["email"] == email
            cont = cookie_from_response(c, WORKSPACE_INTAKE_COOKIE_NAME)
            assert cont and decode_signup_token(cont, PURPOSE_CONTINUE)["email"] == email

            # link is reusable until it expires
            again = await ac.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token})
            assert again.status_code == 200

            s = await ac.get(
                "/api/v1/public/workspace-intake/session",
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"},
            )
            assert s.status_code == 200 and s.json()["email"] == email and s.json()["company_name"] == "Ann Freight Inc"
            ac.cookies.clear()  # the client jar kept the continuation cookie from consume
            assert (await ac.get("/api/v1/public/workspace-intake/session")).status_code == 401

            # tampered / wrong-purpose links are refused
            bad = await ac.post("/api/v1/public/workspace-intake/consume", json={"intake_token": token + "x"})
            assert bad.status_code == 400
            wrong = await ac.post("/api/v1/public/workspace-intake/consume", json={"intake_token": cont})
            assert wrong.status_code == 400
    after = (
        await _count(PlatformWorkspaceIntakeRequest),
        await _count(PlatformOnboardingPayload),
        await _count(PlatformOTPToken),
    )
    assert after == before


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_db_signup_requires_valid_continuation_cookie():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        with _mail_and_limits():
            none = await ac.post("/api/v1/public/signup", json=signup_body(slug, email))
            assert none.status_code == 403
            other = await ac.post(
                "/api/v1/public/signup",
                json=signup_body(slug, email),
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie('someone@else.com')}"},
            )
            assert other.status_code == 403  # cookie email != payload.email
            junk = await ac.post(
                "/api/v1/public/signup",
                json=signup_body(slug, email),
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}=junk"},
            )
            assert junk.status_code == 403


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_db_signup_row_counts_only_one_otp_row():
    from app.models.platform import (
        OTPPurpose,
        PlatformOnboardingPayload,
        PlatformOTPToken,
        PlatformOwnerProfile,
        PlatformSecurityEvent,
        PlatformTenant,
        PlatformUser,
        PlatformWorkspaceIntakeRequest,
    )

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    other_tables = (
        PlatformWorkspaceIntakeRequest,
        PlatformOnboardingPayload,
        PlatformTenant,
        PlatformUser,
        PlatformOwnerProfile,
        PlatformSecurityEvent,
    )
    before = [await _count(m) for m in other_tables]
    otp_before = await _count(PlatformOTPToken)
    async with _client() as ac:
        with _mail_and_limits():
            for _ in range(2):  # a second attempt replaces the first OTP row
                r = await ac.post(
                    "/api/v1/public/signup",
                    json=signup_body(slug, email),
                    headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
                )
                assert r.status_code == 201, r.text
                assert r.json().get("signup_id") is None
    draft = cookie_from_response(r, COOKIE_DRAFT)
    claims = decode_signup_token(draft, PURPOSE_DRAFT)
    assert claims["email"] == email and claims["workspace_slug"] == slug
    assert "password" not in claims and "password_hash" not in claims
    set_cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith(f"{COOKIE_DRAFT}="))
    assert "HttpOnly" in set_cookie and "SameSite=lax" in set_cookie.replace("Lax", "lax")

    assert [await _count(m) for m in other_tables] == before  # no draft, no user, no tenant, no event
    assert await _count(PlatformOTPToken) == otp_before + 1
    n = await _count(
        PlatformOTPToken,
        PlatformOTPToken.email == email,
        PlatformOTPToken.purpose == OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
        PlatformOTPToken.onboarding_payload_id.is_(None),
    )
    assert n == 1

    # abandon at step 3: cancel clears the OTP row
    async with _client() as ac:
        c = await ac.post(
            "/api/v1/public/cancel-signup", headers={"Cookie": f"{COOKIE_DRAFT}={draft}"}
        )
    assert c.status_code == 200
    assert await _count(PlatformOTPToken, PlatformOTPToken.email == email) == 0


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_db_verify_otp_without_valid_draft_creates_nothing():
    from app.models.platform import PlatformTenant, PlatformUser

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    body = {"email": email, "otp": "612088", "password": "password123456", "confirm_password": "password123456"}
    async with _client() as ac:
        with _mail_and_limits():
            r = await ac.post(
                "/api/v1/public/signup",
                json=signup_body(slug, email),
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
            )
            draft = cookie_from_response(r, COOKIE_DRAFT)
            tampered = draft[:-3] + ("AAA" if not draft.endswith("AAA") else "BBB")
            wrong_email = encode_signup_token(
                PURPOSE_DRAFT, {"email": "x@y.co", "workspace_slug": slug}, timedelta(minutes=5)
            )
            expired = encode_signup_token(PURPOSE_DRAFT, {"email": email, "workspace_slug": slug}, timedelta(seconds=-5))
            wrong_purpose = continue_cookie(email)
            for cookie in (None, "garbage", tampered, wrong_email, expired, wrong_purpose):
                headers = {"Cookie": f"{COOKIE_DRAFT}={cookie}"} if cookie else {}
                v = await ac.post("/api/v1/public/verify-otp", json=body, headers=headers)
                assert v.status_code == 400, (cookie, v.text)
            mismatch = await ac.post(
                "/api/v1/public/verify-otp",
                json={**body, "confirm_password": "different-password-1"},
                headers={"Cookie": f"{COOKIE_DRAFT}={draft}"},
            )
            assert mismatch.status_code == 400
            wrong_otp = await ac.post(
                "/api/v1/public/verify-otp",
                json={**body, "otp": "000000"},
                headers={"Cookie": f"{COOKIE_DRAFT}={draft}"},
            )
            assert wrong_otp.status_code == 400
    assert await _count(PlatformUser, PlatformUser.email == email) == 0
    assert await _count(PlatformTenant, PlatformTenant.slug == slug) == 0


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_db_slug_taken_at_commit_is_409_and_nothing_is_created():
    from app.core.database import AsyncSessionLocal
    from app.models.platform import OTPPurpose, PlatformOTPToken, PlatformTenant, PlatformUser

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    body = {"email": email, "otp": "612088", "password": "password123456", "confirm_password": "password123456"}
    async with _client() as ac:
        with _mail_and_limits():
            r = await ac.post(
                "/api/v1/public/signup",
                json=signup_body(slug, email),
                headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
            )
            assert r.status_code == 201, r.text
            draft = cookie_from_response(r, COOKIE_DRAFT)

            # someone else grabs the web address between step 3 and the commit
            async with AsyncSessionLocal() as db:
                taken = PlatformTenant(name="Taken", slug=slug, status="ACTIVE", db_status="NOT_CREATED")
                db.add(taken)
                await db.commit()
                taken_id = taken.id
            try:
                v = await ac.post(
                    "/api/v1/public/verify-otp", json=body, headers={"Cookie": f"{COOKIE_DRAFT}={draft}"}
                )
                assert v.status_code == 409, v.text
                assert "another web address" in v.json()["detail"]
                assert "access_token" not in v.cookies
                assert await _count(PlatformUser, PlatformUser.email == email) == 0
                assert await _count(PlatformTenant, PlatformTenant.slug == slug) == 1  # only the one that was there
                # OTP not consumed and the draft cookie still verifies: the user can go back to step 3
                assert (
                    await _count(
                        PlatformOTPToken,
                        PlatformOTPToken.email == email,
                        PlatformOTPToken.purpose == OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
                        PlatformOTPToken.consumed_at.is_(None),
                    )
                    == 1
                )
                assert decode_signup_token(draft, PURPOSE_DRAFT)["workspace_slug"] == slug
            finally:
                async with AsyncSessionLocal() as db:
                    row = await db.get(PlatformTenant, taken_id)
                    if row is not None:
                        await db.delete(row)
                    await db.commit()
                async with AsyncSessionLocal() as db:
                    from sqlalchemy import delete

                    await db.execute(delete(PlatformOTPToken).where(PlatformOTPToken.email == email))
                    await db.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_commit_creates_company_with_chosen_password_and_prefill_reads_committed_records():
    from app.models.platform import (
        PlatformOnboardingPayload,
        PlatformTenant,
        PlatformWorkspaceIntakeRequest,
    )
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    drafts_before = await _count(PlatformOnboardingPayload)
    intake_before = await _count(PlatformWorkspaceIntakeRequest)
    async with _client() as ac:
        sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
    assert vr.status_code == 200, vr.text
    assert vr.json()["slug"] == slug
    assert vr.json()["requires_company_setup"] is True and vr.json()["workspace_url"].endswith("/company-setup")
    # the commit clears both signup cookies
    cleared = [h for h in vr.headers.get_list("set-cookie") if h.startswith((f"{COOKIE_DRAFT}=", f"{WORKSPACE_INTAKE_COOKIE_NAME}="))]
    assert len(cleared) == 2
    assert await _count(PlatformOnboardingPayload) == drafts_before
    assert await _count(PlatformWorkspaceIntakeRequest) == intake_before
    assert await _count(PlatformTenant, PlatformTenant.slug == slug) == 1
    assert await _count(PlatformTenant, PlatformTenant.slug == slug, PlatformTenant.name == "Flow Test Inc") == 1

    async with _client() as anon:  # the host alone must never open the company profile
        hh = {"host": f"{slug}.truckerp.me"}
        base = "/api/v1/public/company-setup"
        denied_all = [
            await anon.get(f"{base}/prefill", headers=hh),
            await anon.get(f"{base}/document?storage_key=x", headers=hh),
            await anon.post(base, json={"save_for_later": True}, headers=hh),
            await anon.post(f"{base}/w9-upload", files={"file": ("w9.pdf", b"%PDF-1.4", "application/pdf")}, headers=hh),
        ]
        assert [d.status_code for d in denied_all] == [401, 401, 401, 401]
        assert "owner_email" not in (await anon.get("/api/v1/public/company-setup/prefill", headers={"host": f"{slug}.truckerp.me"})).text
    async with _client() as ac:
        ac.cookies.update(vr.cookies)  # signed in as the owner by the OTP step
        pf = await ac.get(
            "/api/v1/public/company-setup/prefill", headers={"host": f"{slug}.truckerp.me"}
        )
    assert pf.status_code == 200, pf.text
    pre = pf.json()["prefill"]
    assert pre["company_legal_name"] == "Flow Test Inc" and pre["owner_email"] == email
    assert not any(pre["address"].values())  # no company address yet; the owner's address is never copied into it
    assert "owner_address" not in pre  # the public prefill never exposes the owner's home address

    # the owner address travelled in the draft cookie and landed in BOTH places
    from sqlalchemy import select, text

    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformOwnerProfile

    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
        owner = await db.get(PlatformOwnerProfile, t.owner_profile_id)
        assert (owner.address_street, owner.address_city, owner.address_region) == ("12 Owner Lane", "Brampton", "ON")
        assert (owner.address_postal_code, owner.address_country) == ("L6Y 1A1", "CA")
        assert t.owner_person_user_id
    from app.deps.tenant_db import open_tenant_session_by_id

    async for tdb in open_tenant_session_by_id(int(t.id)):
        row = (
            await tdb.execute(
                text("SELECT street_address, city, region, postal_code, country FROM people WHERE user_id = :u"),
                {"u": t.owner_person_user_id},
            )
        ).one()
        assert tuple(row) == ("12 Owner Lane", "Brampton", "ON", "L6Y 1A1", "CA")
        break


def test_signup_needs_company_name_in_the_intake_cookie_and_ignores_company_fields():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    fake = _FakeDB()
    old_cookie = continue_cookie(email)
    no_company = encode_signup_token(PURPOSE_CONTINUE, {**intake_fields(email), "company_name": ""}, timedelta(minutes=5))
    with _fake_api(fake) as (c, _sent):
        r = c.post(
            "/api/v1/public/signup",
            json=signup_body(slug, email),
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={no_company}"},
        )
        assert r.status_code == 403
        r = c.post(
            "/api/v1/public/signup",
            json={**signup_body(slug, email), "company_legal_name": "Other Co"},
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={old_cookie}"},
        )
        assert r.status_code == 201, r.text
    claims = decode_signup_token(cookie_from_response(r, COOKIE_DRAFT), PURPOSE_DRAFT)
    assert claims["company_name"] == "Flow Test Inc"
    assert claims["address"] == {
        "street": "12 Owner Lane", "city": "Brampton", "region": "ON", "postal_code": "L6Y 1A1", "country": "CA",
    }  # normalized postal; nothing stored before OTP


def test_signup_requires_owner_address():
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    body = signup_body(f"wi{uuid.uuid4().hex[:8]}", email)
    del body["address"]
    with _fake_api(_FakeDB()) as (c, _sent):
        r = c.post(
            "/api/v1/public/signup", json=body,
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
    assert r.status_code == 422


@pytest.mark.parametrize(
    "country,postal,ok",
    [
        ("CA", "L6Y 1A1", True), ("CA", "l6y1a1", True), ("CA", "12345", False), ("CA", "D6Y 1A1", False),
        ("US", "12345", True), ("US", "12345-6789", True), ("US", "L6Y 1A1", False), ("US", "1234", False),
    ],
)
def test_owner_address_postal_follows_country(country, postal, ok):
    from pydantic import ValidationError

    from app.schemas.signup import SignupOwnerAddress

    base = {"street": "1 Main", "city": "X", "region": "ON", "postal_code": postal, "country": country}
    if ok:
        assert SignupOwnerAddress(**base).postal_code
    else:
        with pytest.raises(ValidationError):
            SignupOwnerAddress(**base)


def test_company_setup_accepts_partial_and_empty_data_and_never_gates():
    from app.schemas.signup import CompanySetupRequest
    from app.routers.me import _account_setup_missing

    req = CompanySetupRequest()
    assert not req.address.street and req.usdot_number is None
    assert CompanySetupRequest(address={"street": " "}).address.street == ""
    # the postal code is normalized when it is saved (FIELD_RULES), not by the form schema
    from app.services.text_normalize import normalize_row

    sent = CompanySetupRequest(address={"country": "CA", "postal": "m5v1a1"}).address
    row, _ = normalize_row("company_profile", {"address_postal": sent.postal, "address_country": sent.country})
    assert row["address_postal"] == "M5V 1A1"
    assert CompanySetupRequest(usdot_number="  ").usdot_number is None
    tenant = type("T", (), {"country_code": "CA"})()
    assert _account_setup_missing(tenant) == (False, [], "CA")


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_company_setup_is_optional_partial_and_company_address_is_separate_from_owner():
    from app.models.platform import PlatformTenant
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        _sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
        assert vr.status_code == 200, vr.text
        h = {"host": f"{slug}.truckerp.me"}
        r = await ac.post("/api/v1/public/company-setup", json={"save_for_later": True}, headers=h)
        assert r.status_code == 200, r.text
        r = await ac.post(
            "/api/v1/public/company-setup",
            json={"usdot_number": "123456", "address": {"country": "CA", "postal": "m5v1a1"}},
            headers=h,
        )
        assert r.status_code == 200, r.text
        bad = await ac.post("/api/v1/public/company-setup", json={"mc_number": "12"}, headers=h)
        assert bad.status_code == 422
        pre = (await ac.get("/api/v1/public/company-setup/prefill", headers=h)).json()["prefill"]
    assert pre["company_name"] == "Flow Test Inc" and pre["owner_name"] == "Flow Test"
    assert pre["address"]["street"] == "" and pre["address"]["postal"] == "M5V 1A1"  # never the owner's 12 Owner Lane
    assert pre["usdot_number"] == "123456"
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
    from app.services.company_profile import fetch_company_profile

    p = await fetch_company_profile(int(t.id))
    assert p.legal_name == "Flow Test Inc" and p.setup_completed_at is not None


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
@pytest.mark.parametrize(
    "mobile,work,want_mobile,want_work,want_platform",
    [
        ("4165550142", None, "+14165550142", None, "+14165550142"),
        (None, "(905) 555-0100", None, "+19055550100", "+19055550100"),
        ("1 (416) 555-0142", "9055550100", "+14165550142", "+19055550100", "+19055550100"),
    ],
)
async def test_verify_otp_writes_owner_phones_to_people_and_platform(mobile, work, want_mobile, want_work, want_platform):
    from sqlalchemy import text

    from app.core.database import AsyncSessionLocal
    from app.deps.tenant_db import open_tenant_session_by_id
    from app.models.platform import PlatformOwnerProfile, PlatformTenant
    from tests.support import signup_flow

    real = signup_flow.signup_body
    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    with patch.object(signup_flow, "signup_body", lambda s, e: {**real(s, e), "mobile_phone": mobile, "work_phone": work}):
        async with _client() as ac:
            _sr, vr = await signup_flow.async_signup_and_commit(ac, slug, email, "password123456")
    assert vr.status_code == 200, vr.text
    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
        owner = await db.scalar(select(PlatformOwnerProfile).where(PlatformOwnerProfile.email_normalized == email))
        assert owner.phone == want_platform
    async for tdb in open_tenant_session_by_id(int(t.id)):
        row = (
            await tdb.execute(
                text("SELECT mobile_phone, work_phone, phone FROM people WHERE user_id = :u"),
                {"u": t.owner_person_user_id},
            )
        ).one()
        assert tuple(row) == (want_mobile, want_work, None)  # legacy people.phone untouched
        break


def test_signup_needs_at_least_one_phone_and_validates_by_country():
    from pydantic import ValidationError

    from app.schemas.signup import SignupRequest

    base = signup_body("wi-slug-1", "a@example.com")
    SignupRequest(**{**base, "mobile_phone": "416-555-0142", "work_phone": None})
    SignupRequest(**{**base, "mobile_phone": None, "work_phone": "+44 20 7946 0958"})
    SignupRequest(**{**base, "mobile_phone": "4165550142", "work_phone": "9055550100"})
    for bad in ({"mobile_phone": None, "work_phone": None}, {"mobile_phone": " ", "work_phone": ""},
                {"mobile_phone": "555-0142", "work_phone": None}, {"mobile_phone": "123", "work_phone": None}):
        with pytest.raises(ValidationError):
            SignupRequest(**{**base, **bad})


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_company_phone_is_the_companys_own_e164_and_never_reaches_the_owner_profile():
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformOwnerProfile, PlatformTenant
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        _sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
        r = await ac.post("/api/v1/public/company-setup", json={"company_phone": "(519) 555-0188"},
                          headers={"host": f"{slug}.truckerp.me"})
        assert r.status_code == 200, r.text
        pre = (await ac.get("/api/v1/public/company-setup/prefill", headers={"host": f"{slug}.truckerp.me"})).json()["prefill"]
    assert pre["company_phone"] == "+15195550188"
    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
        owner = await db.get(PlatformOwnerProfile, t.owner_profile_id)
        assert owner.phone == "+15551234567"


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_company_profile_lives_in_the_company_database():
    from sqlalchemy import text

    from app.core.database import AsyncSessionLocal
    from app.deps.tenant_db import open_tenant_session_by_id
    from app.models.platform import PlatformTenant
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        _sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
        assert vr.status_code == 200, vr.text
        async with AsyncSessionLocal() as db:
            t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))

        async def row():
            async for tdb in open_tenant_session_by_id(int(t.id)):
                return (
                    await tdb.execute(
                        text("SELECT legal_name, address_street, address_city, usdot_number, company_phone, "
                             "setup_completed_at FROM company_profile WHERE tenant_id = :t"),
                        {"t": int(t.id)},
                    )
                ).one()

        # created at provisioning: legal name = company name, nothing else, not completed
        assert tuple(await row()) == ("Flow Test Inc", None, None, None, None, None)
        h = {"host": f"{slug}.truckerp.me"}
        r = await ac.post(
            "/api/v1/public/company-setup",
            json={"usdot_number": "123456", "company_phone": "(519) 555-0188",
                  "address": {"street": "99 Depot Rd", "city": "Kitchener", "country": "CA"}},
            headers=h,
        )
        assert r.status_code == 200, r.text
        legal, street, city, dot, phone, done = await row()
        assert (legal, street, city, dot, phone) == ("Flow Test Inc", "99 Depot Rd", "Kitchener", "123456", "+15195550188")
        assert done is not None
        # the prefill is served from the company database
        pre = (await ac.get("/api/v1/public/company-setup/prefill", headers=h)).json()["prefill"]
        assert pre["usdot_number"] == "123456" and pre["address"]["street"] == "99 Depot Rd"
        # the admin Company Profile page reads the same company-database row
        ha = {**h, "Cookie": f"access_token={cookie_from_response(vr, 'access_token')}"}
        cp = await ac.get("/api/v1/admin/company-profile", headers=ha)
        assert cp.status_code == 200, cp.text
        j = cp.json()
        assert (j["legal_name"], j["street"], j["usdot_number"], j["company_phone"]) == (
            "Flow Test Inc", "99 Depot Rd", "123456", "+15195550188")


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_every_company_profile_reader_uses_the_company_database():
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    from app.services.company_contact import get_canonical_company_contact_for_documents
    from app.services.load_parser_tenant_identity_exclusion import build_load_parser_tenant_identity_exclusion_for_tenant
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        _sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
        h = {"host": f"{slug}.truckerp.me"}
        ha = {**h, "Cookie": f"access_token={cookie_from_response(vr, 'access_token')}"}
        r = await ac.post(
            "/api/v1/public/company-setup",
            json={"legal_name": "Flow Test Logistics Ltd", "usdot_number": "7654321", "mc_number": "445566",
                  "company_phone": "(519) 555-0188", "company_email": "Ops@FlowTest.example",
                  "address": {"street": "99 Depot Rd", "city": "Kitchener", "region": "ON", "postal": "n2r0n4", "country": "CA"}},
            headers=h,
        )
        assert r.status_code == 200, r.text
        # /api/v1/me and /auth/me: company_profile block from the company DB
        me = (await ac.get("/api/v1/me", headers=ha)).json()
        assert me["company_profile"]["legal_name"] == "Flow Test Logistics Ltd"
        assert me["company_profile"]["address"]["city"] == "Kitchener" and me["requires_account_setup"] is False
        am = (await ac.get("/api/v1/auth/me", headers=ha)).json()
        assert am["company_profile"]["address"]["postal"] == "N2R 0N4"
        # W9: upload lands on the company row and downloads only by that key
        up = await ac.post("/api/v1/public/company-setup/w9-upload", headers=h,
                           files={"file": ("w9.pdf", b"%PDF-1.4 test", "application/pdf")})
        assert up.status_code == 200, up.text
        key = up.json()["storage_key"]
        assert (await ac.get("/api/v1/public/company-setup/document", params={"storage_key": key}, headers=h)).status_code == 200
        assert (await ac.get("/api/v1/public/company-setup/document", params={"storage_key": f"{slug}/nope.pdf"}, headers=h)).status_code == 404
    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
        contact = await get_canonical_company_contact_for_documents(int(t.id), db)
        assert contact.is_document_ready and contact.contact.legal_name == "Flow Test Logistics Ltd"
        excl = await build_load_parser_tenant_identity_exclusion_for_tenant(db, tenant_id=int(t.id))
    assert excl["mc_numbers"] == ["445566"] and excl["usdot_numbers"] == ["7654321"]
    assert "5195550188" in excl["phones"] and "flowtest.example" in excl["email_domains"]


@pytest.mark.asyncio
async def test_failed_company_profile_read_fails_loudly_and_is_never_cached_as_empty():
    from types import SimpleNamespace

    import app.deps.tenant_db as tdb_mod
    from app.services import company_profile as cp
    from app.services import load_parser_tenant_identity_exclusion as ex

    class _Db:
        async def scalar(self, *_a, **_k):
            return SimpleNamespace(name="Our Carrier Inc")

    def _boom(_tenant_id):
        raise RuntimeError("company db down")

    tid = 987654
    ex.invalidate_load_parser_tenant_identity_cache()
    with patch.object(tdb_mod, "open_tenant_session_by_id", _boom):
        assert await cp.fetch_company_profile(tid) is None  # soft mode (display blocks): logged, None
        with pytest.raises(RuntimeError):
            await cp.fetch_company_profile(tid, strict=True)
        with pytest.raises(RuntimeError):  # parser path: raises, nothing cached
            await ex.get_load_parser_tenant_identity_exclusion(_Db(), tenant_id=tid)

    good = SimpleNamespace(legal_name="Our Carrier Ltd", mc_number="445566", usdot_number="7654321",
                           company_phone="+15195550188", company_email="ops@ours.example",
                           address_street="99 Depot Rd", address_city="Kitchener", address_postal="N2R 0N4")

    async def _ok(_tenant_id, *, strict=False):
        return good

    with patch.object(ex, "fetch_company_profile", _ok):
        out = await ex.get_load_parser_tenant_identity_exclusion(_Db(), tenant_id=tid)
    assert out["mc_numbers"] == ["445566"] and "Our Carrier Ltd" in out["names"]  # not the degraded name-only result
    ex.invalidate_load_parser_tenant_identity_cache()


@pytest.mark.asyncio
@pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")
async def test_company_phone_and_email_can_be_cleared_and_omitted_fields_are_kept():
    from tests.support.signup_flow import async_signup_and_commit

    email = f"wi_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"wi{uuid.uuid4().hex[:8]}"
    h = {"host": f"{slug}.truckerp.me"}

    async def prefill(ac):
        return (await ac.get("/api/v1/public/company-setup/prefill", headers=h)).json()["prefill"]

    async with _client() as ac:
        _sr, vr = await async_signup_and_commit(ac, slug, email, "password123456")
        assert vr.status_code == 200, vr.text
        r = await ac.post("/api/v1/public/company-setup",
                          json={"company_phone": "(519) 555-0188", "company_email": "ops@ours.example"}, headers=h)
        assert r.status_code == 200, r.text
        assert (await prefill(ac))["company_phone"] == "+15195550188"
        # omitted -> kept
        assert (await ac.post("/api/v1/public/company-setup", json={"usdot_number": "123456"}, headers=h)).status_code == 200
        assert (await prefill(ac))["company_phone"] == "+15195550188"
        # explicit blank -> cleared (phone only; email omitted so it stays)
        assert (await ac.post("/api/v1/public/company-setup", json={"company_phone": ""}, headers=h)).status_code == 200
        pre = await prefill(ac)
        assert pre["company_phone"] is None
        # email cleared too
        assert (await ac.post("/api/v1/public/company-setup", json={"company_email": " "}, headers=h)).status_code == 200
        from app.services.company_profile import fetch_company_profile
        from app.core.database import AsyncSessionLocal
        from app.models.platform import PlatformTenant

        async with AsyncSessionLocal() as db:
            t = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
        assert (await fetch_company_profile(int(t.id))).company_email is None
