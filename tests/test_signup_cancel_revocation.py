"""Signup cancellation revokes THAT attempt (owner 2026-12-14). Throwaway group: needs the Platform DB built by the migrations (pf03).

REAL: routes, signed tokens, the revocation table, the OTP table. SIMULATED: outgoing mail and the in-process limiters."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select

from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.models.platform import PlatformOTPToken, SignupAttemptRevocation
from app.services.signup_revocation import hash_attempt_id
from app.utils.signup_tokens import COOKIE_DRAFT, PURPOSE_CONTINUE, PURPOSE_INTAKE, decode_signup_token
from tests.support.signup_flow import cookie_from_response, signup_body
from tests.test_signup_draft_until_otp import SKIP_NO_DB, _client, _count, _mail_and_limits

pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable from here")]
INTAKE = "/api/v1/public/workspace-intake"


async def start(ac, sent, email):
    r = await ac.post(INTAKE, json={"first_name": "Ann", "last_name": "Owner", "email": email, "confirm_email": email, "phone_number": "+14165550123",
                                    "company_name": "Ann Freight Inc", "selected_package_code": "FREE_TRIAL"})
    assert r.status_code == 200, r.text
    token = sent.await_args.kwargs["continue_url"].split("intake_token=", 1)[1]
    c = await ac.post(f"{INTAKE}/consume", json={"intake_token": token})
    assert c.status_code == 200, c.text
    return token, cookie_from_response(c, WORKSPACE_INTAKE_COOKIE_NAME)


async def request_otp(ac, cont, email, slug):
    r = await ac.post("/api/v1/public/signup", json=signup_body(slug, email), headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
    assert r.status_code == 201, r.text
    return cookie_from_response(r, COOKIE_DRAFT)


async def otp_rows(email):
    return await _count(PlatformOTPToken, PlatformOTPToken.email == email, PlatformOTPToken.consumed_at.is_(None))


async def revocation_rows():
    return await _count(SignupAttemptRevocation)


async def test_each_emailed_link_is_its_own_attempt_and_carries_an_id_into_cookie_and_draft():
    email = f"rv_{uuid.uuid4().hex[:8]}@example.com"
    async with _client() as ac:
        with _mail_and_limits() as sent:
            t1, c1 = await start(ac, sent, email)
            t2, c2 = await start(ac, sent, email)
            a1, a2 = decode_signup_token(t1, PURPOSE_INTAKE)["aid"], decode_signup_token(t2, PURPOSE_INTAKE)["aid"]
            assert a1 and a2 and a1 != a2
            assert decode_signup_token(c1, PURPOSE_CONTINUE)["aid"] == a1
            draft = await request_otp(ac, c1, email, f"rv{uuid.uuid4().hex[:8]}")
            assert decode_signup_token(draft, "wi_draft")["aid"] == a1


async def test_cancel_before_otp_kills_the_link_the_continuation_session_and_refresh():
    email = f"rv_{uuid.uuid4().hex[:8]}@example.com"
    async with _client() as ac:
        with _mail_and_limits() as sent:
            token, cont = await start(ac, sent, email)
            ok = await ac.get(f"{INTAKE}/session", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
            assert ok.status_code == 200
            before = await revocation_rows()
            ac.cookies.clear()
            x = await ac.post("/api/v1/public/cancel-signup", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
            assert x.status_code == 200
            assert await revocation_rows() == before + 1
            ac.cookies.clear()
            assert (await ac.post(f"{INTAKE}/consume", json={"intake_token": token})).status_code == 400            # reopening the original link
            assert (await ac.get(f"{INTAKE}/session", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})).status_code == 401   # old session / back button
            blocked = await ac.post("/api/v1/public/signup", json=signup_body("rvx" + uuid.uuid4().hex[:6], email), headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
            assert blocked.status_code == 403


async def test_cancel_after_requesting_otp_kills_draft_pending_code_and_link_and_a_cancelled_draft_cannot_verify():
    email = f"rv_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"rv{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        with _mail_and_limits() as sent:
            token, cont = await start(ac, sent, email)
            draft = await request_otp(ac, cont, email, slug)
            assert await otp_rows(email) == 1
            assert (await ac.get("/api/v1/public/signup/draft", headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})).json()["active"] is True
            ac.cookies.clear()
            x = await ac.post("/api/v1/public/cancel-signup", headers={"Cookie": f"{COOKIE_DRAFT}={draft}; {WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
            assert x.status_code == 200
            assert await otp_rows(email) == 0                                                                        # pending code removed
            ac.cookies.clear()
            assert (await ac.get("/api/v1/public/signup/draft", headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})).json()["active"] is False
            v = await ac.post("/api/v1/public/verify-otp", json={"email": email, "otp": "612088", "password": "Sup3r-Secret-Pw!x", "confirm_password": "Sup3r-Secret-Pw!x"},
                              headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
            assert v.status_code == 400                                                                              # cannot be completed through the old draft
            rs = await ac.post("/api/v1/public/resend-otp", json={"email": email}, headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
            assert rs.status_code == 400
            assert (await ac.post(f"{INTAKE}/consume", json={"intake_token": token})).status_code == 400
            assert await otp_rows(email) == 0


async def test_cancel_does_not_touch_an_independent_attempt_and_the_same_email_can_start_fresh():
    email = f"rv_{uuid.uuid4().hex[:8]}@example.com"
    async with _client() as ac:
        with _mail_and_limits() as sent:
            t1, c1 = await start(ac, sent, email)
            t2, c2 = await start(ac, sent, email)                                                                    # a second, independent attempt
            ac.cookies.clear()
            assert (await ac.post("/api/v1/public/cancel-signup", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={c1}"})).status_code == 200
            ac.cookies.clear()
            assert (await ac.post(f"{INTAKE}/consume", json={"intake_token": t1})).status_code == 400
            assert (await ac.post(f"{INTAKE}/consume", json={"intake_token": t2})).status_code == 200                # untouched
            assert (await ac.get(f"{INTAKE}/session", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={c2}"})).status_code == 200
            t3, c3 = await start(ac, sent, email)                                                                    # fresh signup, same email
            assert await request_otp(ac, c3, email, f"rv{uuid.uuid4().hex[:8]}")


async def test_revocation_stores_only_a_hash_and_expired_rows_are_swept_on_the_next_cancel():
    from app.core.database import AsyncSessionLocal
    from datetime import datetime, timedelta, timezone
    email = f"rv_{uuid.uuid4().hex[:8]}@example.com"
    old_hash = "f" * 64
    async with AsyncSessionLocal() as db:
        db.add(SignupAttemptRevocation(attempt_hash=old_hash, revoked_at=datetime.now(timezone.utc) - timedelta(days=3), expires_at=datetime.now(timezone.utc) - timedelta(days=2)))
        await db.commit()
    async with _client() as ac:
        with _mail_and_limits() as sent:
            token, cont = await start(ac, sent, email)
            aid = decode_signup_token(token, PURPOSE_INTAKE)["aid"]
            ac.cookies.clear()
            await ac.post("/api/v1/public/cancel-signup", headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={cont}"})
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(SignupAttemptRevocation))).scalars().all()
        hashes = {r.attempt_hash for r in rows}
        assert old_hash not in hashes and hash_attempt_id(aid) in hashes
        assert aid not in "".join(hashes) and email not in "".join(hashes)
        mine = next(r for r in rows if r.attempt_hash == hash_attempt_id(aid))
        assert mine.expires_at > datetime.now(timezone.utc) + timedelta(hours=23)


async def test_cancel_with_no_session_is_harmless_and_never_deletes_companies():
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    async with AsyncSessionLocal() as db:
        tenants = int(await db.scalar(select(func.count()).select_from(PlatformTenant)) or 0)
    async with _client() as ac:
        r = await ac.post("/api/v1/public/cancel-signup")
        assert r.status_code == 200
    async with AsyncSessionLocal() as db:
        assert int(await db.scalar(select(func.count()).select_from(PlatformTenant)) or 0) == tenants
