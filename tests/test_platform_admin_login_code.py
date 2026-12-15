"""Platform admin emailed sign-in code, failed-password streak + Turnstile, audit events, unlock."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.core import config
from app.core.database import AsyncSessionLocal
from app.models.platform_admin import PlatformAdminLoginChallenge
from app.services.platform_admin_login import streak_count
from tests.support.platform_admin_helpers import (  # noqa: F401
    PASSWORD,
    admin_env,
    client,
    drop_admin,
    events_for,
    make_admin,
    platform_admin_tables,
    sign_in,
)

LOGIN = "/api/v1/platform/auth/login"
VERIFY = "/api/v1/platform/auth/verify-code"
RESEND = "/api/v1/platform/auth/resend-code"


async def _password_step(ac, email):
    r = await ac.post(LOGIN, json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["challenge_id"]


def _wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


async def test_password_ok_sends_code_and_sets_no_cookie_until_code_is_verified(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            r = await ac.post(LOGIN, json={"email": email, "password": PASSWORD})
            assert r.status_code == 200 and r.json()["step"] == "code_required"
            assert "set-cookie" not in r.headers
            assert len(admin_env) == 1 and admin_env[0][0] == email
            code = admin_env[0][1]
            assert len(code) == 6 and code.isdigit()
            assert (await ac.get("/api/v1/platform/auth/me")).status_code == 401
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
            bad = await ac.post(VERIFY, json={"challenge_id": r.json()["challenge_id"], "code": _wrong(code)})
            assert bad.status_code == 400 and "set-cookie" not in bad.headers
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
        async with AsyncSessionLocal() as db:
            ch = await db.scalar(select(PlatformAdminLoginChallenge).where(PlatformAdminLoginChallenge.id == r.json()["challenge_id"]))
            assert ch.code_hash != code and len(ch.code_hash) == 64
            assert 590 <= (ch.expires_at - ch.created_at).total_seconds() <= 610
    finally:
        await drop_admin(email)


async def test_correct_code_signs_in_once_only(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid = await _password_step(ac, email)
            code = admin_env[-1][1]
            ok = await ac.post(VERIFY, json={"challenge_id": cid, "code": code})
            assert ok.status_code == 200 and COOKIE_IN(ok)
            again = await ac.post(VERIFY, json={"challenge_id": cid, "code": code})
            assert again.status_code == 400
        assert await events_for(email) == ["code_sent", "login_ok", "code_failed"]
    finally:
        await drop_admin(email)


def COOKIE_IN(resp) -> bool:
    return "platform_admin_session" in resp.headers.get("set-cookie", "")


async def test_wrong_code_is_generic_and_counts(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid = await _password_step(ac, email)
            r = await ac.post(VERIFY, json={"challenge_id": cid, "code": _wrong(admin_env[-1][1])})
            assert r.status_code == 400
            assert r.json()["detail"]["detail"] == "Invalid or expired code."
        async with AsyncSessionLocal() as db:
            assert (await db.scalar(select(PlatformAdminLoginChallenge.attempts).where(PlatformAdminLoginChallenge.id == cid))) == 1
    finally:
        await drop_admin(email)


async def test_expired_code_rejected(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid = await _password_step(ac, email)
            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(PlatformAdminLoginChallenge)
                    .where(PlatformAdminLoginChallenge.id == cid)
                    .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
                )
                await db.commit()
            r = await ac.post(VERIFY, json={"challenge_id": cid, "code": admin_env[-1][1]})
            assert r.status_code == 400 and not COOKIE_IN(r)
    finally:
        await drop_admin(email)


async def test_five_wrong_tries_kill_the_challenge_even_for_the_right_code(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid = await _password_step(ac, email)
            code = admin_env[-1][1]
            last = None
            for _ in range(5):
                last = await ac.post(VERIFY, json={"challenge_id": cid, "code": _wrong(code)})
                assert last.status_code == 400
            assert last.json()["detail"]["reason"] == "too_many_attempts"
            r = await ac.post(VERIFY, json={"challenge_id": cid, "code": code})
            assert r.status_code == 400 and not COOKIE_IN(r)
            assert "locked" in await events_for(email)
    finally:
        await drop_admin(email)


async def test_resend_replaces_code_carries_attempts_and_is_rate_limited(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid1 = await _password_step(ac, email)
            code1 = admin_env[-1][1]
            for _ in range(3):
                await ac.post(VERIFY, json={"challenge_id": cid1, "code": _wrong(code1)})
            r = await ac.post(RESEND, json={"challenge_id": cid1})
            assert r.status_code == 200
            cid2, code2 = r.json()["challenge_id"], admin_env[-1][1]
            assert cid2 != cid1
            assert (await ac.post(VERIFY, json={"challenge_id": cid1, "code": code1})).status_code == 400
            for _ in range(2):
                await ac.post(VERIFY, json={"challenge_id": cid2, "code": _wrong(code2)})
            dead = await ac.post(VERIFY, json={"challenge_id": cid2, "code": code2})
            assert dead.status_code == 400  # 3 + 2 wrong tries used the whole budget
    finally:
        await drop_admin(email)


async def test_resend_is_limited_by_the_step_up_issue_limiter(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid = await _password_step(ac, email)  # issue 1 of 5 per hour per email
            for _ in range(4):
                r = await ac.post(RESEND, json={"challenge_id": cid})
                assert r.status_code == 200
                cid = r.json()["challenge_id"]
            r = await ac.post(RESEND, json={"challenge_id": cid})
            assert r.status_code == 429
    finally:
        await drop_admin(email)


async def test_resend_then_new_code_signs_in(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            cid1 = await _password_step(ac, email)
            r = await ac.post(RESEND, json={"challenge_id": cid1})
            ok = await ac.post(VERIFY, json={"challenge_id": r.json()["challenge_id"], "code": admin_env[-1][1]})
            assert ok.status_code == 200 and COOKIE_IN(ok)
    finally:
        await drop_admin(email)


async def test_three_failures_arm_streak_turnstile_and_audit_rows(admin_env, monkeypatch):
    email = await make_admin()
    monkeypatch.setattr(config.settings, "turnstile_secret_key", "ts-secret")
    monkeypatch.setattr(config.settings, "turnstile_site_key", "ts-site")
    verified: list[str] = []

    async def fake_verify(token):
        verified.append(token)
        return token == "good-token"

    monkeypatch.setattr("app.services.platform_admin_login.verify_turnstile_token", fake_verify)
    try:
        async with client() as ac:
            for _ in range(3):
                r = await ac.post(LOGIN, json={"email": email, "password": "wrong-wrong-wrong"})
                assert r.status_code == 401
            assert await streak_count(email) == 3
            gated = await ac.post(LOGIN, json={"email": email, "password": PASSWORD})
            assert gated.status_code == 403
            assert gated.json()["detail"]["turnstile_site_key"] == "ts-site"
            assert admin_env == []
            bad = await ac.post(LOGIN, json={"email": email, "password": PASSWORD, "turnstile_token": "bad"})
            assert bad.status_code == 403
            from app.utils.rate_limit import login_per_tenant_email

            login_per_tenant_email._timestamps.clear()  # 5/hour/email limiter is already used up by the attempts above
            good = await ac.post(LOGIN, json={"email": email, "password": PASSWORD, "turnstile_token": "good-token"})
            assert good.status_code == 200 and len(admin_env) == 1
            # streak is only cleared by a finished sign-in
            assert await streak_count(email) == 3
            ok = await ac.post(VERIFY, json={"challenge_id": good.json()["challenge_id"], "code": admin_env[-1][1]})
            assert ok.status_code == 200
            assert await streak_count(email) == 0
        ev = await events_for(email)
        assert ev[:4] == ["login_password_failed"] * 2 + ["login_password_failed", "locked"]
        assert "code_sent" in ev and ev[-1] == "login_ok"
    finally:
        await drop_admin(email)


async def test_turnstile_not_required_when_not_configured(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            for _ in range(4):
                assert (await ac.post(LOGIN, json={"email": email, "password": "wrong-wrong-wrong"})).status_code == 401
            assert (await ac.post(LOGIN, json={"email": email, "password": PASSWORD})).status_code == 200
    finally:
        await drop_admin(email)


async def test_secret_without_site_key_never_demands_a_check_the_page_cannot_show(admin_env, monkeypatch, caplog):
    """Owner 2026-12-15: with TURNSTILE_SECRET_KEY set but TURNSTILE_SITE_KEY missing, Platform sign-in said "Complete the
    verification below" with nothing below it. The check is now skipped (loud configuration log); password and code still apply."""
    import logging
    email = await make_admin()
    monkeypatch.setattr(config.settings, "turnstile_secret_key", "ts-secret")
    monkeypatch.setattr(config.settings, "turnstile_site_key", "")
    try:
        async with client() as ac:
            for _ in range(4):
                assert (await ac.post(LOGIN, json={"email": email, "password": "wrong-wrong-wrong"})).status_code == 401
            assert await streak_count(email) >= 3
            with caplog.at_level(logging.ERROR, logger="app.services.platform_admin_login"):
                r = await ac.post(LOGIN, json={"email": email, "password": PASSWORD})
            assert r.status_code == 200 and len(admin_env) == 1          # code emailed; no session until the code is entered
        assert "turnstile_configuration_error" in caplog.text
    finally:
        await drop_admin(email)


async def test_platform_sign_ins_never_use_the_hourly_allowance_but_wrong_passwords_do(admin_env):
    """Owner 2026-12-15: only FAILED sign-ins count toward the 5-per-hour email limit. Old limiter: 3 sign-ins + 4 wrong passwords = 7
    requests, the 6th was refused. (Each sign-in also emails a code; that separate cap of 5 codes per hour is unchanged.)"""
    from app.utils.rate_limit import login_per_ip, login_per_tenant_email, login_tenant_email_bucket_key
    email = await make_admin()
    try:
        async with client() as ac:
            login_per_ip._timestamps.clear()
            for i in range(3):
                assert (await ac.post(LOGIN, json={"email": email, "password": PASSWORD})).status_code == 200, i
            assert len(login_per_tenant_email._timestamps[login_tenant_email_bucket_key(0, email)]) == 0     # sign-ins counted nothing
            for _ in range(4):
                assert (await ac.post(LOGIN, json={"email": email, "password": "wrong-wrong-wrong"})).status_code == 401
            assert len(login_per_tenant_email._timestamps[login_tenant_email_bucket_key(0, email)]) == 4     # only wrong passwords counted
            assert (await ac.post(LOGIN, json={"email": email, "password": PASSWORD})).status_code == 200    # 8th request: old limit refused it
            assert (await ac.post(LOGIN, json={"email": email, "password": "wrong-wrong-wrong"})).status_code == 401   # 5th wrong
            blocked = await ac.post(LOGIN, json={"email": email, "password": PASSWORD})
            assert blocked.status_code == 429                                                                  # 5 wrong passwords: blocked
    finally:
        await drop_admin(email)


async def test_unknown_email_failures_also_count_and_audit_stores_no_secrets(admin_env):
    ghost = "ghost-nobody@example.test"
    try:
        async with client() as ac:
            for _ in range(2):
                await ac.post(LOGIN, json={"email": ghost, "password": "wrong-wrong-wrong"})
        assert await streak_count(ghost) == 2
        assert await events_for(ghost) == ["login_password_failed"] * 2
        from app.models.platform_admin import PlatformAdminAuthEvent

        assert {c.name for c in PlatformAdminAuthEvent.__table__.columns} == {
            "id", "occurred_at", "event", "admin_id", "email_fingerprint", "ip", "user_agent",
        }
    finally:
        await drop_admin(ghost)


async def test_unlock_tool_clears_a_platform_admin_streak(admin_env):
    operator = await make_admin(super_admin=True)   # unlocking another admin is owner-only (owner 2026-12-15)
    victim = await make_admin()
    try:
        async with client() as ac:
            for _ in range(3):
                await ac.post(LOGIN, json={"email": victim, "password": "wrong-wrong-wrong"})
            assert await streak_count(victim) == 3
            await sign_in(ac, operator, admin_env)
            r = await ac.post("/api/v1/platform/testing/unlock-platform-admin", json={"email": victim})
            assert r.status_code == 200, r.text
            assert r.json()["streak_before"] == 3
            assert r.json()["cleared"]["platform_admin_login_fail_streaks"]["rows_deleted"] == 1
            assert await streak_count(victim) == 0
        assert (await events_for(victim))[-1] == "unlocked"
    finally:
        await drop_admin(operator)
        await drop_admin(victim)


async def test_unlock_route_needs_the_session(admin_env):
    async with client() as ac:
        r = await ac.post("/api/v1/platform/testing/unlock-platform-admin", json={"email": "x@example.test"})
    assert r.status_code == 401
