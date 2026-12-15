"""Platform sign-in hardening (owner 2026-12-15): server-side logout, fresh sign-in for money changes, enforced must-change-password,
super-admin-only unlock, and the real visitor address behind nginx. Throwaway database only (creates Platform admins)."""
from __future__ import annotations

import os
import time
import uuid
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import delete

ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"
PW = "Harbour-Lantern-2048"
NEWPW = "Granite-Meadow-7731-x"
LINES = [
    {"package_code": "BASIC", "offered": True, "monthly_cents": 14900, "included_units": 5, "included_seats": 2},
    {"package_code": "PRO", "offered": True, "monthly_cents": 29900, "included_units": 10, "included_seats": 4},
    {"package_code": "ENTERPRISE", "offered": False},
]


# ---- the real visitor address behind nginx (no database needed) ----------------------------------------------------------------------
TRUSTED = "172.16.0.0/12,10.0.0.0/8,192.168.0.0/16"   # same default as scripts/start_api_with_ssm.sh


async def _seen_ip(client_addr: str, xff: str | None) -> str:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
    seen: list[str] = []

    async def app(scope, receive, send):
        seen.append(scope["client"][0])

    mw = ProxyHeadersMiddleware(app, trusted_hosts=TRUSTED)
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    await mw({"type": "http", "client": (client_addr, 5555), "headers": headers}, None, None)
    return seen[0]


@pytest.mark.asyncio
async def test_behind_nginx_the_visitor_address_is_used_and_cannot_be_forged():
    assert await _seen_ip("172.29.0.5", "203.0.113.9") == "203.0.113.9"                 # nginx passes the visitor: used
    assert await _seen_ip("172.29.0.5", "198.51.100.1, 203.0.113.9") == "203.0.113.9"   # visitor forged the first entry: nginx's append wins
    assert await _seen_ip("203.0.113.50", "198.51.100.1") == "203.0.113.50"             # not from nginx: header ignored
    assert await _seen_ip("172.29.0.5", None) == "172.29.0.5"                           # no header: unchanged


def test_start_script_trusts_only_private_ranges_never_everything():
    from pathlib import Path
    s = Path(__file__).resolve().parents[1].joinpath("scripts/start_api_with_ssm.sh").read_text()
    assert "--proxy-headers" in s and "--forwarded-allow-ips" in s and TRUSTED in s
    assert '"*"' not in s.split("exec uvicorn")[1]





async def _make(super_admin=True, must_change=False):
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformUser
    from app.models.platform_admin import PlatformAdmin
    from app.utils.password import hash_password
    uid, email = str(uuid.uuid4()), f"ops_{uuid.uuid4().hex[:8]}@truckerp.me"
    async with AsyncSessionLocal() as db:
        db.add(PlatformUser(id=uid, email=email, is_email_verified=True, status="ACTIVE"))
        await db.flush()
        a = PlatformAdmin(platform_user_id=uid, email=email, password_hash=hash_password(PW), is_active=True,
                          is_super_admin=super_admin, must_change_password=must_change)
        db.add(a)
        await db.commit()
        await db.refresh(a)
        return a


def _cookie(admin, **kw):
    from app.services.platform_admin_session import COOKIE_NAME, issue_session_token
    return {"Cookie": f"{COOKIE_NAME}={issue_session_token(admin, **kw)}"}


@pytest.fixture
async def client():
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import BillingAuditEvent, CataloguePrice, CatalogueVersion, SubscriptionGrant

    async def wipe():
        async with AsyncSessionLocal() as db:
            for m in (SubscriptionGrant, BillingAuditEvent, CataloguePrice, CatalogueVersion):
                await db.execute(delete(m))
            await db.commit()
    await wipe()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"host": "truckerp.me"}) as ac:
        yield ac
    await wipe()


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_logout_ends_the_session_on_the_server_so_a_copied_cookie_stops_working(client):
    a = await _make()
    copied = _cookie(a)                                              # what an attacker would hold
    assert (await client.get("/api/v1/platform/auth/me", headers=copied)).status_code == 200
    out = await client.post("/api/v1/platform/auth/logout", headers=copied)
    assert out.status_code == 200
    assert (await client.get("/api/v1/platform/auth/me", headers=copied)).status_code == 401      # same cookie, now dead
    assert (await client.get("/api/v1/platform/billing/catalogue", headers=copied)).status_code == 401
    from app.core.database import AsyncSessionLocal
    from app.models.platform_admin import PlatformAdmin
    async with AsyncSessionLocal() as db:
        fresh_row = await db.get(PlatformAdmin, a.id)
        assert fresh_row.session_version == 1
        db.expunge(fresh_row)
    a = fresh_row
    assert (await client.get("/api/v1/platform/auth/me", headers=_cookie(a))).status_code == 200  # a NEW sign-in works


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_existing_cookies_without_a_version_still_work_until_logout(client):
    """The migration must not sign anyone out: a cookie issued before pf06 has no "sv" and counts as version 0."""
    import jwt
    from app.services import platform_admin_session as ps
    a = await _make()
    tok = ps.issue_session_token(a)
    claims = jwt.decode(tok, ps._signing_key(), algorithms=["HS256"])
    claims.pop("sv"); claims.pop("auth_at")
    old = jwt.encode(claims, ps._signing_key(), algorithm="HS256")
    assert (await client.get("/api/v1/platform/auth/me", headers={"Cookie": f"{ps.COOKIE_NAME}={old}"})).status_code == 200


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_money_changes_need_a_fresh_signin_but_reading_does_not(client):
    a = await _make()
    stale = _cookie(a, auth_at=int(time.time()) - 20 * 60)           # signed in 20 minutes ago
    assert (await client.get("/api/v1/platform/billing/catalogue", headers=stale)).status_code == 200
    r = await client.post("/api/v1/platform/billing/catalogue/versions", headers=stale, json={"trial_days": 14, "lines": LINES})
    assert r.status_code == 403 and "sign in again" in r.json()["detail"]
    tid = await _any_tenant()
    r = await client.post(f"/api/v1/platform/billing/tenants/{tid}/grants", headers=stale,
                          json={"reason": "TruckERP demo company", "review_by": (date.today() + timedelta(days=90)).isoformat()})
    assert r.status_code == 403
    fresh = _cookie(a, auth_at=int(time.time()) - 5 * 60)
    assert (await client.post("/api/v1/platform/billing/catalogue/versions", headers=fresh, json={"trial_days": 14, "lines": LINES})).status_code == 201


async def _any_tenant() -> int:
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    async with AsyncSessionLocal() as db:
        return int(await db.scalar(select(PlatformTenant.id).order_by(PlatformTenant.id).limit(1)))


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_temporary_password_only_opens_the_change_password_form(client):
    a = await _make(must_change=True)
    h = _cookie(a)
    me = await client.get("/api/v1/platform/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    for path in ("/api/v1/platform/tenants", "/api/v1/platform/billing/catalogue", "/api/v1/platform/billing/tenants/1"):
        r = await client.get(path, headers=h)
        assert r.status_code == 403 and r.json()["detail"] == "PASSWORD_CHANGE_REQUIRED", path
    from app.utils import rate_limit as rl
    rl.login_per_tenant_email._timestamps.clear()
    assert (await client.post("/api/v1/platform/auth/change-password", headers=h, json={"current_password": "wrong-wrong-wrong-1", "new_password": NEWPW})).status_code == 400
    assert (await client.post("/api/v1/platform/auth/change-password", headers=h, json={"current_password": PW, "new_password": PW})).status_code == 400
    assert (await client.post("/api/v1/platform/auth/change-password", headers=h, json={"current_password": PW, "new_password": "short"})).status_code == 422
    ok = await client.post("/api/v1/platform/auth/change-password", headers=h, json={"current_password": PW, "new_password": NEWPW})
    assert ok.status_code == 200 and ok.json()["must_change_password"] is False
    assert (await client.get("/api/v1/platform/tenants", headers=h)).status_code == 401           # the old cookie (and any copy) is ended
    new_cookie = ok.headers["set-cookie"].split(";")[0]
    assert (await client.get("/api/v1/platform/tenants", headers={"Cookie": new_cookie})).status_code == 200   # this browser stays signed in
    # changing the password is not a fresh sign-in: money changes still need password + emailed code
    assert (await client.post("/api/v1/platform/billing/catalogue/versions", headers={"Cookie": new_cookie},
                              json={"trial_days": 14, "lines": LINES})).status_code in (201, 403)


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_password_change_keeps_the_original_signin_time(client):
    a = await _make(must_change=True)
    old = int(time.time()) - 40 * 60
    from app.utils import rate_limit as rl
    rl.login_per_tenant_email._timestamps.clear()
    ok = await client.post("/api/v1/platform/auth/change-password", headers=_cookie(a, auth_at=old), json={"current_password": PW, "new_password": NEWPW})
    assert ok.status_code == 200
    cookie = {"Cookie": ok.headers["set-cookie"].split(";")[0]}
    r = await client.post("/api/v1/platform/billing/catalogue/versions", headers=cookie, json={"trial_days": 14, "lines": LINES})
    assert r.status_code == 403 and "sign in again" in r.json()["detail"]      # 40 minutes since the real sign-in: no shortcut via the password form


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_only_the_owner_can_unlock_a_platform_admin(client):
    owner, staff = await _make(True), await _make(False)
    body = {"email": owner.email}
    assert (await client.post("/api/v1/platform/testing/unlock-platform-admin", headers=_cookie(staff), json=body)).status_code == 403
    assert (await client.post("/api/v1/platform/testing/unlock-platform-admin", headers=_cookie(owner), json=body)).status_code == 200
