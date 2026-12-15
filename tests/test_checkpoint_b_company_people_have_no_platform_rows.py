"""Checkpoint B: company people live only in the company database (tenant_users + people).

No platform_users / platform_tenant_user_map / platform_tenant_members / tenant_memberships rows exist for them.
"""
from __future__ import annotations

import os
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.platform import PlatformOwnerProfile, PlatformTenant, PlatformUser
from tests.support.signup_flow import async_signup_and_commit, cookie_from_response

SKIP_NO_DB = not os.environ.get("DATABASE_URL")


@pytest.fixture(autouse=True)
def _no_login_throttle(monkeypatch):
    """The in-process login limiters are shared by the whole test session; these tests are not about throttling.
    Some earlier tests leave TEST_BYPASS_AUTH set; these are real-sign-in tests, so it is cleared."""
    monkeypatch.delenv("TEST_BYPASS_AUTH", raising=False)
    with (
        patch("app.routers.auth.rate_limit_login_ip", AsyncMock()),
        patch("app.routers.auth.rate_limit_login_tenant_email", AsyncMock()),
    ):
        yield


pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(SKIP_NO_DB, reason="platform DB (DATABASE_URL) not reachable")]


def _client(host: str = "truckerp.me") -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url=f"http://{host}")


async def _count(model, *where) -> int:
    async with AsyncSessionLocal() as db:
        return int(await db.scalar(select(func.count()).select_from(model).where(*where)) or 0)


async def _tables_missing() -> bool:
    """The legacy platform login tables no longer exist (dropped by revision 0049)."""
    from sqlalchemy import text

    async with AsyncSessionLocal() as db:
        found = (
            await db.execute(
                text(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name IN "
                    "('platform_tenant_members','tenant_memberships','platform_tenant_user_map','user_invites')"
                )
            )
        ).all()
    return not found


async def _signup(ac, slug: str, email: str, password: str):
    _sr, vr = await async_signup_and_commit(ac, slug, email, password)
    assert vr.status_code == 200, vr.text
    async with AsyncSessionLocal() as db:
        tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
    return vr, tenant


async def test_signup_creates_no_platform_user_map_or_membership_rows_and_signed_in_user_comes_from_company_db():
    email = f"cb_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"cb{uuid.uuid4().hex[:8]}"
    users_before = await _count(PlatformUser)
    async with _client() as ac:
        vr, tenant = await _signup(ac, slug, email, "password123456")
        h = {"host": f"{slug}.truckerp.me", "Cookie": f"access_token={cookie_from_response(vr, 'access_token')}"}

        # nothing for the company person on the platform side
        assert await _count(PlatformUser) == users_before
        assert await _count(PlatformUser, PlatformUser.email == email) == 0
        assert await _tables_missing()
        assert await _count(PlatformOwnerProfile, PlatformOwnerProfile.email_normalized == email) == 1
        assert tenant.owner_person_user_id

        # signed-in user = tenant_users + people
        me = (await ac.get("/api/v1/auth/me", headers=h)).json()
        assert (me["first_name"], me["last_name"], me["email"], me["role"]) == ("Flow", "Test", email, "TENANT_ADMIN")
        assert me["user_id"] == tenant.owner_person_user_id

        # sign in with the password (no platform rows involved)
        c2 = _client(f"{slug}.truckerp.me")
        async with c2 as ac2:
            r = await ac2.post("/api/v1/auth/login", json={"email": email, "password": "password123456"})
            assert r.status_code == 200, r.text
        # People list + RBAC member list work; RBAC members are tenant-local only
        people = (await ac.get("/api/v1/people", headers=h)).json()
        owner = next(p for p in people if (p.get("email") or "").lower() == email)
        detail = (await ac.get(f"/api/v1/people/{owner['id']}", headers=h)).json()
        assert detail["tenant_user_id"] is not None
        members = (await ac.get("/api/v1/admin/rbac/members", headers=h)).json()
        assert [m["member_source"] for m in members] == ["tenant"]

        # account actions: tenant-mode paths (self-protection + last-admin guard)
        acct = (await ac.get(f"/api/v1/people/{owner['id']}/account", headers=h)).json()
        assert acct["email"] == email and acct["access_level"] and acct["membership_status"] == "active"
        assert (await ac.post(f"/api/v1/people/{owner['id']}/account/suspend", headers=h)).status_code == 400  # yourself
        assert (await ac.post(f"/api/v1/people/{owner['id']}/account/remove-workspace-access", headers=h)).status_code == 400
        r = await ac.patch(f"/api/v1/people/{owner['id']}/account/access-level", headers=h, json={"access_level": "READ_ONLY"})
        assert r.status_code == 400 and "last admin" in r.text  # only admin cannot be demoted
        assert (await ac.get(f"/api/v1/people/{owner['id']}/account/sign-in-security", headers=h)).status_code == 200

        # People audit log resolves actors from the company database
        await ac.patch(f"/api/v1/people/{owner['id']}", headers=h, json={"notes": "checkpoint b"})
        log = await ac.get(f"/api/v1/people/{owner['id']}/audit-log", headers=h)
        assert log.status_code == 200, log.text


ADD_CO_BODY = lambda slug2: {  # noqa: E731
    "workspace_slug": slug2, "company_legal_name": "Second Co", "first_name": "Flow", "last_name": "Test",
    "phone": "(416) 555-0142",
    "address": {"street": "1 Second St", "city": "Toronto", "region": "ON", "postal": "M5V 1A1", "country": "CA"},
}


async def test_adding_another_company_is_switched_off_and_creates_nothing():
    """Owner 2026-12-15: one company per email; another company only from the owner's portal later."""
    email = f"cb_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"cb{uuid.uuid4().hex[:8]}"
    slug2 = f"cb{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        vr, tenant = await _signup(ac, slug, email, "password123456")
        token = cookie_from_response(vr, "access_token")
        r = await ac.post("/api/v1/auth/workspaces", headers={"Cookie": f"access_token={token}"}, json=ADD_CO_BODY(slug2))
        assert r.status_code == 403 and r.json()["detail"]["code"] == "ADD_COMPANY_NOT_AVAILABLE", r.text
    async with AsyncSessionLocal() as db:
        assert await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug2)) is None


async def test_owner_can_add_another_company_without_any_platform_user(monkeypatch):
    """The switched-off flow still works when enabled, so the future portal design starts from working code."""
    from app.routers import auth
    monkeypatch.setattr(auth, "ADDITIONAL_COMPANY_ENABLED", True)
    email = f"cb_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"cb{uuid.uuid4().hex[:8]}"
    slug2 = f"cb{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        vr, tenant = await _signup(ac, slug, email, "password123456")
        token = cookie_from_response(vr, "access_token")
        # not signed in -> refused
        r = await ac.post("/api/v1/auth/workspaces", json={})
        assert r.status_code in (401, 422)
        r = await ac.post(
            "/api/v1/auth/workspaces",
            headers={"Cookie": f"access_token={token}"},
            json={
                "workspace_slug": slug2, "company_legal_name": "Second Co", "first_name": "Flow", "last_name": "Test",
                "phone": "(416) 555-0142",
                "address": {"street": "1 Second St", "city": "Toronto", "region": "ON", "postal": "M5V 1A1", "country": "CA"},
            },
        )
        assert r.status_code == 200, r.text
        assert r.json()["slug"] == slug2
        new_token = cookie_from_response(r, "access_token")
        assert new_token and new_token != token

    async with AsyncSessionLocal() as db:
        t2 = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug2))
        assert t2.owner_profile_id == tenant.owner_profile_id  # one owner, two companies
        assert t2.owner_person_user_id and t2.owner_person_user_id != tenant.owner_person_user_id
        assert t2.status == "ACTIVE" and t2.db_status == "READY"
    assert await _count(PlatformUser, PlatformUser.email == email) == 0
    async with _client(f"{slug2}.truckerp.me") as ac2:  # same credentials work on the new company
        r = await ac2.post("/api/v1/auth/login", json={"email": email, "password": "password123456"})
        assert r.status_code == 200, r.text


async def test_session_of_one_company_is_refused_on_another_companys_host():
    e1, e2 = (f"cb_{uuid.uuid4().hex[:8]}@example.com" for _ in range(2))
    s1, s2 = (f"cb{uuid.uuid4().hex[:8]}" for _ in range(2))
    async with _client() as ac:
        vr1, _t1 = await _signup(ac, s1, e1, "password123456")
        await _signup(ac, s2, e2, "password123456")
        token1 = cookie_from_response(vr1, "access_token")
        ok = await ac.get("/api/v1/auth/me", headers={"host": f"{s1}.truckerp.me", "Cookie": f"access_token={token1}"})
        assert ok.status_code == 200
        bad = await ac.get("/api/v1/auth/me", headers={"host": f"{s2}.truckerp.me", "Cookie": f"access_token={token1}"})
        assert bad.status_code in (401, 403)  # company 1's session never works on company 2


async def test_member_is_denied_admin_routes_and_suspend_remove_switch_off_their_login():
    from sqlalchemy import text

    from app.deps.tenant_db import open_tenant_session_by_id
    from app.utils.password import hash_password

    owner_email = f"cb_{uuid.uuid4().hex[:8]}@example.com"
    member_email = f"cbm_{uuid.uuid4().hex[:8]}@example.com"
    slug = f"cb{uuid.uuid4().hex[:8]}"
    async with _client() as ac:
        vr, tenant = await _signup(ac, slug, owner_email, "password123456")
        owner_h = {"host": f"{slug}.truckerp.me", "Cookie": f"access_token={cookie_from_response(vr, 'access_token')}"}

        # a read-only member of the same company (a person + a login, both in the company database)
        async for tdb in open_tenant_session_by_id(int(tenant.id)):
            pid = (
                await tdb.execute(
                    text("INSERT INTO people (tenant_id, first_name, last_name, email, status, created_at, updated_at) "
                         "VALUES (:t, 'Mem', 'Ber', :e, 'ACTIVE', now(), now()) RETURNING id"),
                    {"t": int(tenant.id), "e": member_email},
                )
            ).scalar_one()
            await tdb.execute(
                text("INSERT INTO tenant_users (tenant_id, email_norm, password_hash, status, workspace_status, workspace_role, "
                     "person_id, created_at, updated_at) VALUES (:t, :e, :h, 'ACTIVE', 'active', 'TENANT_MEMBER', :p, now(), now())"),
                {"t": int(tenant.id), "e": member_email, "h": hash_password("memberpass12345"), "p": pid},
            )
            await tdb.commit()
            break

        async with _client(f"{slug}.truckerp.me") as mc:
            r = await mc.post("/api/v1/auth/login", json={"email": member_email, "password": "memberpass12345"})
            assert r.status_code == 200, r.text
            member_token = cookie_from_response(r, "access_token")
        member_h = {"host": f"{slug}.truckerp.me", "Cookie": f"access_token={member_token}"}

        me = (await ac.get("/api/v1/auth/me", headers=member_h)).json()
        assert (me["first_name"], me["last_name"], me["role"]) == ("Mem", "Ber", "TENANT_MEMBER")
        # permission DENIED for a member, ALLOWED for the owner
        assert (await ac.get("/api/v1/admin/rbac/members", headers=member_h)).status_code == 403
        assert (await ac.get("/api/v1/admin/rbac/members", headers=owner_h)).status_code == 200
        assert (await ac.post(f"/api/v1/people/{pid}/account/suspend", headers=member_h)).status_code == 403

        # suspend -> their session and sign-in stop; reactivate -> work again
        assert (await ac.post(f"/api/v1/people/{pid}/account/suspend", headers=owner_h)).status_code == 200
        assert (await ac.get("/api/v1/auth/me", headers=member_h)).status_code in (401, 403)
        async with _client(f"{slug}.truckerp.me") as mc:
            assert (await mc.post("/api/v1/auth/login", json={"email": member_email, "password": "memberpass12345"})).status_code in (401, 403)
        assert (await ac.post(f"/api/v1/people/{pid}/account/reactivate", headers=owner_h)).status_code == 200
        assert (await ac.get("/api/v1/auth/me", headers=member_h)).status_code == 200

        # access level change is read from the company database on the very next request
        assert (await ac.patch(f"/api/v1/people/{pid}/account/access-level", headers=owner_h,
                               json={"access_level": "FULL_ACCESS"})).status_code == 200
        assert (await ac.get("/api/v1/admin/rbac/members", headers=member_h)).status_code == 200

        # remove access -> login is switched off for good, the person stays in People
        assert (await ac.post(f"/api/v1/people/{pid}/account/remove-workspace-access", headers=owner_h)).status_code == 200
        assert (await ac.get("/api/v1/auth/me", headers=member_h)).status_code in (401, 403)
        assert any(p["id"] == pid for p in (await ac.get("/api/v1/people", headers=owner_h)).json())
