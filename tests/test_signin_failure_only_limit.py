"""Sign-in limit counts only FAILED sign-ins (owner 2026-12-15). Before: every login request (success, sign-out then sign-in again,
captcha prompt) used one of 5 hourly slots, so ordinary use or a few captcha prompts locked a user out for an hour.
Throwaway database only (creates a real workspace)."""
from __future__ import annotations

import os
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.platform import PlatformTenant
from app.utils.auth_identity import normalize_auth_email
from app.utils.rate_limit import clear_login_unlock_throttles_for_tenant_email, login_per_tenant_email, login_tenant_email_bucket_key

pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(os.environ.get("TRUCKERP_TEST_ISOLATED") != "1", reason="throwaway database only")]
PW = "password123456"


async def _workspace():
    from tests.support.signup_flow import async_signup_and_commit
    slug = f"fo_{uuid.uuid4().hex[:8]}"
    email = f"{slug}@example.com"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://truckerp.me") as ac:
        _r, vr = await async_signup_and_commit(ac, slug, email, PW, "612088")
        assert vr.status_code == 200, vr.text
        tenant_slug = str(vr.json().get("slug"))
    async with AsyncSessionLocal() as db:
        tid = int((await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == tenant_slug))).id)
    en = normalize_auth_email(email)
    clear_login_unlock_throttles_for_tenant_email(tid, en)
    return tenant_slug, email, tid, en


def _client(tenant_slug):
    return AsyncClient(transport=ASGITransport(app=app), base_url=f"http://{tenant_slug}.truckerp.me")


async def test_successful_sign_ins_never_use_up_the_hourly_allowance():
    slug, email, tid, en = await _workspace()
    with patch("app.routers.auth.rate_limit_login_ip", AsyncMock()), patch.object(settings, "turnstile_secret_key", ""):
        async with _client(slug) as ac:
            for i in range(9):                                            # the old limit was 5 requests per hour
                r = await ac.post("/api/v1/auth/login", json={"email": email, "password": PW})
                assert r.status_code == 200, (i, r.text)
                await ac.post("/api/v1/auth/logout")
    assert not login_per_tenant_email.is_blocked(login_tenant_email_bucket_key(tid, en))
    assert len(login_per_tenant_email._timestamps[login_tenant_email_bucket_key(tid, en)]) == 0


async def test_five_wrong_passwords_are_allowed_then_the_sixth_attempt_is_blocked_even_with_the_right_password():
    slug, email, tid, en = await _workspace()
    with patch("app.routers.auth.rate_limit_login_ip", AsyncMock()), patch.object(settings, "turnstile_secret_key", ""):
        async with _client(slug) as ac:
            for i in range(5):
                assert (await ac.post("/api/v1/auth/login", json={"email": email, "password": f"wrong-{i}"})).status_code == 401
            blocked = await ac.post("/api/v1/auth/login", json={"email": email, "password": PW})
            assert blocked.status_code == 429 and blocked.json()["detail"]["retry_after_seconds"] > 0
            clear_login_unlock_throttles_for_tenant_email(tid, en)         # the company admin's unlock still clears the hourly block
            after = await ac.post("/api/v1/auth/login", json={"email": email, "password": PW})
            # no longer 429; after 5 wrong passwords the app (by existing design) also asks for an emailed code, so 403 is expected here
            assert after.status_code in (200, 403), after.text


async def test_unknown_email_failures_count_too_so_guessing_is_still_limited():
    slug, _email, tid, _en = await _workspace()
    ghost = f"nobody_{uuid.uuid4().hex[:6]}@example.com"
    with patch("app.routers.auth.rate_limit_login_ip", AsyncMock()), patch.object(settings, "turnstile_secret_key", ""):
        async with _client(slug) as ac:
            codes = [(await ac.post("/api/v1/auth/login", json={"email": ghost, "password": "x"})).status_code for _ in range(6)]
    assert codes == [401, 401, 401, 401, 401, 429]


async def test_captcha_prompts_do_not_use_the_allowance():
    """3 wrong passwords arm the captcha; any number of captcha prompts after that must not lock the user, and solving it works."""
    slug, email, tid, en = await _workspace()
    with (patch("app.routers.auth.rate_limit_login_ip", AsyncMock()),
          patch.object(settings, "turnstile_secret_key", "unit-secret"), patch.object(settings, "turnstile_site_key", "unit-site")):
        async with _client(slug) as ac:
            for i in range(3):
                assert (await ac.post("/api/v1/auth/login", json={"email": email, "password": f"wrong-{i}"})).status_code == 401
            for _ in range(8):                                             # captcha demanded, no token: 403, never 429
                assert (await ac.post("/api/v1/auth/login", json={"email": email, "password": PW})).status_code == 403
            with patch("app.services.login_password_abuse.verify_turnstile_token", new_callable=AsyncMock, return_value=True):
                ok = await ac.post("/api/v1/auth/login", json={"email": email, "password": PW, "turnstile_token": "solved"})
            assert ok.status_code == 200, ok.text
    assert len(login_per_tenant_email._timestamps[login_tenant_email_bucket_key(tid, en)]) == 3   # only the 3 wrong passwords counted
