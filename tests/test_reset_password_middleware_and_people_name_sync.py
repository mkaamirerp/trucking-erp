"""Bug fixes: (1) reset-password must resolve the company via the REAL tenant middleware;
(2) People PATCH of first/last name keeps tenant_users (login identity) in sync.

Unit tests only (mocked sessions); the middleware and the reset_password handler are real.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.main  # noqa: F401  (registers all ORM mappers)
from app.middleware import tenant_context as tc
from app.routers import auth as auth_router
from app.routers import people_workspace as pw
from app.utils.password import verify_password

GOOD_TOKEN = "tok-for-company-a"


def _tenants():
    mk = lambda i, slug: SimpleNamespace(
        id=i, slug=slug, status="ACTIVE", db_status="READY", tenant_auth_mode="tenant", db_name=f"tenant_{i}"
    )
    return {"co-a": mk(1, "co-a"), "co-b": mk(2, "co-b")}


class _PlatformSession:
    """Resolves PlatformTenant by slug or id; every other lookup (e.g. platform_users) finds nothing."""

    def __init__(self, tenants):
        self.by_slug = tenants
        self.by_id = {t.id: t for t in tenants.values()}

    async def scalar(self, stmt):
        params = list(stmt.compile().params.values())
        for p in params:
            if isinstance(p, str) and p in self.by_slug:
                return self.by_slug[p]
            if isinstance(p, int) and p in self.by_id and "platform_tenants" in str(stmt):
                return self.by_id[p]
        return None

    async def commit(self):
        pass


def test_tenant_mode_reset_goes_through_real_middleware(monkeypatch):
    # Other tests may leak TEST_BYPASS_AUTH; this test must exercise real host-based resolution.
    monkeypatch.delenv("TEST_BYPASS_AUTH", raising=False)
    tenants = _tenants()
    platform = _PlatformSession(tenants)
    # Only company A's tenant_users holds the token.
    tu_a = SimpleNamespace(password_hash=None, password_reset_token_hash=auth_router._hash_reset_token(GOOD_TOKEN),
                           password_reset_expires_at=None, session_version=1)

    async def fake_open_tenant_session(tenant_id):
        tdb = MagicMock()
        found = tu_a if int(tenant_id) == 1 else None
        tdb.scalar = AsyncMock(return_value=found)
        tdb.commit = AsyncMock()
        tdb.refresh = AsyncMock()
        yield tdb

    @asynccontextmanager
    async def fake_session_local():
        yield platform

    app = FastAPI()
    app.add_middleware(tc.TenantContextMiddleware)
    app.include_router(auth_router.router)

    async def _db():
        yield platform

    app.dependency_overrides[auth_router.get_db] = _db
    body = {"token": GOOD_TOKEN, "new_password": "A-brand-new-pass-123"}
    with patch.object(tc.settings, "base_domain", "truckerp.me"), \
         patch.object(tc, "AsyncSessionLocal", fake_session_local), \
         patch.object(auth_router, "open_tenant_session_by_id", fake_open_tenant_session), \
         patch.object(auth_router, "rate_limit_forgot_password", AsyncMock(), create=True):
        client = TestClient(app)
        # Other company's host: same token must be refused and must not change A's row.
        r_b = client.post("/api/v1/auth/reset-password", json=body, headers={"host": "co-b.truckerp.me"})
        assert r_b.status_code == 400, r_b.text
        assert tu_a.password_hash is None
        # Company A's host: succeeds, password lands on A's tenant user, token cleared.
        r_a = client.post("/api/v1/auth/reset-password", json=body, headers={"host": "co-a.truckerp.me"})
        assert r_a.status_code == 200, r_a.text
        assert verify_password("A-brand-new-pass-123", tu_a.password_hash)
        assert tu_a.password_reset_token_hash is None


def test_reset_password_not_in_middleware_allowlist_but_still_public_auth():
    assert "/api/v1/auth/reset-password" not in tc.DEFAULT_ALLOW_PATHS
    assert "/api/v1/auth/reset-password" in tc.PUBLIC_AUTH_PATHS


@pytest.mark.asyncio
async def test_people_patch_name_syncs_tenant_users():
    person = SimpleNamespace(id=7, tenant_id=1, first_name="Bob", last_name="Owner", phone=None)
    tu = SimpleNamespace(first_name="Bob", last_name="Owner")
    other_field_tu = SimpleNamespace(first_name="Bob", last_name="Owner")
    db = MagicMock()
    db.scalar = AsyncMock(return_value=person)
    scalars_result = MagicMock()
    scalars_result.all.return_value = [tu]
    db.scalars = AsyncMock(return_value=scalars_result)
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    current = SimpleNamespace(member_id="m1", role="TENANT_ADMIN")

    async def run(payload):
        with patch.object(pw, "_require_admin", lambda c: None), \
             patch.object(pw, "sync_operational_drivers_core_from_person", AsyncMock(return_value=[])), \
             patch.object(pw, "sync_driver_profile_license_from_person", AsyncMock()), \
             patch.object(pw, "_commit_people_maintenance", AsyncMock()), \
             patch.object(pw, "build_people_detail_out", AsyncMock(return_value={})), \
             patch.object(pw, "PeoplePatchResultOut", lambda **kw: kw):
            return await pw.patch_person_core(
                7, payload, MagicMock(), tenant_id=1, current_user=current, db=db
            )

    await run(pw.PeopleCorePatch(first_name="Robert", last_name="Employee"))
    assert (tu.first_name, tu.last_name) == ("Robert", "Employee")
    db.scalars.assert_awaited_once()

    # A non-name change must not query/touch tenant_users.
    db.scalars.reset_mock()
    await run(pw.PeopleCorePatch(phone="+14165550999"))
    db.scalars.assert_not_awaited()
    assert (other_field_tu.first_name, other_field_tu.last_name) == ("Bob", "Owner")
