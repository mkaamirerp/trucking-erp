"""Restricted sign-in, enforced by the backend (owner approval 2026-12-14). Throwaway group: REAL provisioning of one company, then the
Platform status is changed to each condition and the REAL routes are called. Mail is simulated; nothing else is."""
from __future__ import annotations

import contextlib
import os
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import create_engine, text, update, select

from app.core.db_url import to_sync_pg_url
from app.services import workspace_access as wa
from tests.test_first_signup_end_to_end import OTP, _admin_url, _signup  # noqa: F401

from app.models.platform import PlatformSubscription, PlatformTenant

pytestmark = pytest.mark.skipif(os.environ.get("TRUCKERP_TEST_ISOLATED") != "1", reason="throwaway database only")
PW = "password123456"
OPERATIONAL = ["/api/v1/loads", "/api/v1/people", "/api/v1/trucks", "/api/v1/pay-runs", "/api/v1/email/overview", "/api/v1/tenant-admin/users"]


# ---- pure classification (no database) --------------------------------------------------------------------------------------------------
def T(status="ACTIVE", db="READY", age_min=60):
    ts = datetime.now(timezone.utc) - timedelta(minutes=age_min)
    return type("Tn", (), dict(status=status, db_status=db, updated_at=ts, created_at=ts))()


@pytest.mark.parametrize("tenant,sub,mode,auth,restricted", [
    (T(), "ACTIVE", "full", True, False), (T(), "TRIAL_ACTIVE", "full", True, False), (T(), None, "full", True, False),
    (T("SUSPENDED"), "ACTIVE", "suspended", True, True),
    (T("ACTIVE"), "CANCELLED", "closed", True, True),
    (T("PENDING_SETUP"), "TRIAL_ACTIVE", "setup", True, True),
    (T("PROVISIONING", "PROVISIONING", 3), "TRIAL_ACTIVE", "provisioning", False, False),
    (T("PROVISIONING", "PROVISIONING", 90), "TRIAL_ACTIVE", "provisioning_failed", False, False),
    (T("PENDING_SETUP", "ERROR", 3), "TRIAL_ACTIVE", "provisioning_failed", False, False),
    (T("PENDING_SETUP", "NOT_CREATED", 2), "TRIAL_ACTIVE", "provisioning", False, False),
    (T("PENDING_SETUP", "NOT_CREATED", 600), "TRIAL_ACTIVE", "abandoned", False, False),
])
def test_classification(tenant, sub, mode, auth, restricted):
    a = wa.classify(tenant, sub)
    assert (a.mode, a.authenticates, a.restricted) == (mode, auth, restricted)
    assert a.general_status and not any(w in (a.message + a.general_status).lower() for w in ("balance", "invoice", "owing", "$"))


def test_allowlists_only_serve_recovery_paths():
    for mode in ("suspended", "closed"):
        assert all(wa.path_allowed(mode, p) for p in ("/api/v1/me", "/api/v1/auth/refresh", "/api/v1/auth/logout", "/api/v1/recovery/status", "/api/v1/recovery/request"))
        assert not any(wa.path_allowed(mode, p) for p in ("/api/v1/loads", "/api/v1/people/1", "/api/v1/email/overview", "/api/v1/tenant-admin/company-profile", "/api/v1/meeting", "/api/v1/recoveryx"))
    assert wa.path_allowed("setup", "/api/v1/tenant-admin/company-profile") and wa.path_allowed("setup", "/api/v1/email/overview")
    assert not wa.path_allowed("setup", "/api/v1/loads")


# ---- the real routes -------------------------------------------------------------------------------------------------------------------
async def set_state(slug, *, status=None, db_status=None, sub=None, age_min=None):
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        t = (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug))).scalar_one()
        vals = {}
        if status is not None: vals["status"] = status
        if db_status is not None: vals["db_status"] = db_status
        if age_min is not None: vals["updated_at"] = datetime.now(timezone.utc) - timedelta(minutes=age_min)
        if vals:
            await db.execute(update(PlatformTenant).where(PlatformTenant.id == t.id).values(**vals))
        if sub is not None:
            await db.execute(update(PlatformSubscription).where(PlatformSubscription.tenant_id == t.id).values(status=sub))
        await db.commit()


@pytest.mark.asyncio
async def test_backend_enforces_each_condition_for_the_owner_and_direct_requests_to_modules_are_refused():
    from app.main import app

    sfx = uuid.uuid4().hex[:8]
    slug, email = f"rs{sfx}", f"rs_{sfx}@example.com"
    h = {"host": f"{slug}.truckerp.me"}
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
            v = await _signup(ac, slug, email, PW)
            assert v.status_code == 200, v.text
            ac.cookies.clear()

            async def login():
                ac.cookies.clear()
                return await ac.post("/api/v1/auth/login", json={"email": email, "password": PW}, headers=h)

            async def get(p): return await ac.get(p, headers=h)

            # ACTIVE: normal access, no restriction anywhere
            assert (await login()).status_code == 200
            me = (await get("/api/v1/me")).json()
            assert me["access_mode"] == "full"
            for p in OPERATIONAL:
                r = await get(p)
                assert not (r.status_code == 403 and "WORKSPACE_RESTRICTED" in r.text), p

            with patch("app.routers.recovery.send_reactivation_request_email", new_callable=AsyncMock) as mail:
                # SUSPENDED: the owner signs in, sees only recovery; every module is refused by the backend
                await set_state(slug, status="SUSPENDED")
                _r = await login()
                assert _r.status_code == 200, _r.text
                assert (await get("/api/v1/me")).json()["access_mode"] == "suspended"
                for p in OPERATIONAL:
                    r = await get(p)
                    assert r.status_code == 403 and r.json()["detail"]["code"] == "WORKSPACE_RESTRICTED" and r.json()["detail"]["mode"] == "suspended", (p, r.text)
                    r = await ac.post(p, json={}, headers=h)
                    assert r.status_code == 403 and r.json()["detail"]["code"] == "WORKSPACE_RESTRICTED", p
                st = (await get("/api/v1/recovery/status")).json()
                assert st["mode"] == "suspended" and st["general_status"] == "Suspended" and st["support_email"] and st["billing_guidance"]
                assert not any(k in st for k in ("balance", "invoices", "reason", "outstanding"))
                assert (await ac.post("/api/v1/recovery/request", json={"kind": "reactivation"}, headers=h)).status_code == 409
                assert (await ac.post("/api/v1/recovery/request", json={"kind": "review"}, headers=h)).status_code == 200
                assert mail.await_args.kwargs["kind"] == "review"
                assert (await get("/api/v1/me")).status_code == 200                                      # still signed in, nothing changed
                async with __import__("app.core.database", fromlist=["x"]).AsyncSessionLocal() as db:
                    assert (await db.execute(select(PlatformTenant.status).where(PlatformTenant.slug == slug))).scalar_one() == "SUSPENDED"   # never auto-reactivated

                # CLOSED: tenant still ACTIVE, subscription cancelled -> reactivation request only
                await set_state(slug, status="ACTIVE", sub="CANCELLED")
                assert (await login()).status_code == 200
                assert (await get("/api/v1/me")).json()["access_mode"] == "closed"
                for p in OPERATIONAL:
                    r = await get(p)
                    assert r.status_code == 403 and r.json()["detail"]["mode"] == "closed", p
                assert (await ac.post("/api/v1/recovery/request", json={"kind": "review"}, headers=h)).status_code == 409
                assert (await ac.post("/api/v1/recovery/request", json={"kind": "reactivation"}, headers=h)).status_code == 200
                assert mail.await_args.kwargs["kind"] == "reactivation"

                # SETUP not finished (database exists): company setup paths only
                await set_state(slug, status="PENDING_SETUP", sub="TRIAL_ACTIVE")
                assert (await login()).status_code == 200
                assert (await get("/api/v1/me")).json()["access_mode"] == "setup"
                r = await get("/api/v1/tenant-admin/company-profile")
                assert not (r.status_code == 403 and "WORKSPACE_RESTRICTED" in r.text)
                r = await get("/api/v1/loads")
                assert r.status_code == 403 and r.json()["detail"]["mode"] == "setup"

            # NO DATABASE: nobody can sign in (the owner's password lives in the company database); no duplicate company is started
            for state, kw in (("provisioning", dict(status="PROVISIONING", db_status="PROVISIONING", age_min=2)),
                              ("provisioning_failed", dict(status="PROVISIONING", db_status="ERROR", age_min=2)),
                              ("abandoned", dict(status="PENDING_SETUP", db_status="NOT_CREATED", age_min=600))):
                await set_state(slug, **kw)
                r = await login()
                assert r.status_code == 403 and "Tenant not ready" in r.text, state
            async with __import__("app.core.database", fromlist=["x"]).AsyncSessionLocal() as db:
                n = (await db.execute(text("select count(*) from platform_tenants where slug = :s"), {"s": slug})).scalar_one()
                assert n == 1

            # back to ACTIVE: normal again
            await set_state(slug, status="ACTIVE", db_status="READY", sub="ACTIVE")
            assert (await login()).status_code == 200 and (await get("/api/v1/me")).json()["access_mode"] == "full"
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()
