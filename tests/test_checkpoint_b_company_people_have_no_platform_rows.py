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
from app.models.platform import (
    PlatformOwnerProfile,
    PlatformTenant,
    PlatformTenantMember,
    PlatformTenantUserMap,
    PlatformUser,
    TenantMembership,
)
from tests.support.signup_flow import async_signup_and_commit, cookie_from_response

SKIP_NO_DB = not os.environ.get("DATABASE_URL")


@pytest.fixture(autouse=True)
def _no_login_throttle():
    """The in-process login limiters are shared by the whole test session; these tests are not about throttling."""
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
        assert await _count(PlatformTenantUserMap, PlatformTenantUserMap.tenant_id == tenant.id) == 0
        assert await _count(PlatformTenantMember, PlatformTenantMember.tenant_id == tenant.id) == 0
        assert await _count(TenantMembership, TenantMembership.tenant_id == tenant.id) == 0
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


async def test_owner_can_add_another_company_without_any_platform_user():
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
    assert await _count(PlatformTenantUserMap, PlatformTenantUserMap.tenant_id.in_([tenant.id, t2.id])) == 0
    async with _client(f"{slug2}.truckerp.me") as ac2:  # same credentials work on the new company
        r = await ac2.post("/api/v1/auth/login", json={"email": email, "password": "password123456"})
        assert r.status_code == 200, r.text
