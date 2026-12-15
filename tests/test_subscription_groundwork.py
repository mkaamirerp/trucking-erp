"""Subscription groundwork (owner 2026-12-15): one current-subscription rule, the signup package kept, a real trial clock that is
observed but enforces nothing. Unit tests need no database; the HTTP test is throwaway-only (REAL provisioning; mail simulated)."""
from __future__ import annotations

import contextlib
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import create_engine, select, text, update
from sqlalchemy.dialects import postgresql

from app.services import subscription_state as ss
from tests.support.signup_flow import COOKIE_DRAFT, WORKSPACE_INTAKE_COOKIE_NAME, continue_cookie, cookie_from_response, signup_body

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def S(**kw):
    base = dict(status="TRIAL_ACTIVE", trial_ends_at=None, trial_started_at=None, package_code=None)
    return SimpleNamespace(**{**base, **kw})


def test_one_rule_orders_by_created_at_then_id():
    sql = str(ss.current_subscription_query(7).compile(dialect=postgresql.dialect()))
    assert "ORDER BY platform_subscriptions.created_at DESC, platform_subscriptions.id DESC" in sql and "LIMIT" in sql


def test_view_reports_trial_days_and_expiry_without_enforcing_anything():
    assert ss.view(None, NOW).exists is False
    v = ss.view(S(trial_started_at=NOW, trial_ends_at=NOW + timedelta(days=14), package_code="PRO"), NOW)
    assert (v.trial_days_left, v.trial_expired, v.package_code) == (14, False, "PRO")
    assert ss.view(S(trial_ends_at=NOW + timedelta(hours=1)), NOW).trial_days_left == 1          # part of a day counts as a day
    assert ss.view(S(trial_ends_at=NOW), NOW).trial_expired is True                             # periods are [start, end)
    assert ss.view(S(trial_ends_at=NOW - timedelta(days=3)), NOW).trial_days_left == 0
    assert ss.view(S(status="ACTIVE", trial_ends_at=NOW - timedelta(days=3)), NOW).trial_expired is False   # paid: no trial clock
    assert ss.view(S(trial_ends_at=None), NOW).trial_expired is False                           # no end date: never "expired"


def test_package_codes_and_trial_window():
    assert ss.valid_package_code("pro") == "PRO" and ss.valid_package_code(" FREE_TRIAL ") == "FREE_TRIAL"
    assert ss.valid_package_code("GOLD") is None and ss.valid_package_code(None) is None
    start, end = ss.trial_window(NOW)
    assert start == NOW and end - start == timedelta(days=ss.TRIAL_DAYS)


# ---- real provisioning --------------------------------------------------------------------------------------------------------------
ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"
OTP, PW = "612088", "password123456"


def _patches():
    from app.utils import rate_limit
    return (patch.object(rate_limit.verify_otp_per_ip, "allow", return_value=True),
            patch("app.routers.public_signup.send_signup_failure_alert", new_callable=AsyncMock),
            patch("app.routers.public_signup.send_signup_welcome_email", new_callable=AsyncMock),
            patch("app.routers.public_signup.send_otp_email", new_callable=AsyncMock),
            patch("app.routers.public_signup.generate_otp", return_value=OTP))


async def _signup(ac, slug, email, package):
    with contextlib.ExitStack() as st:
        for p in _patches():
            st.enter_context(p)
        r = await ac.post("/api/v1/public/signup", json=signup_body(slug, email),
                          headers={"host": "truckerp.me", "Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email, package=package)}"})
        assert r.status_code == 201, r.text
        draft = cookie_from_response(r, COOKIE_DRAFT)
        return await ac.post("/api/v1/public/verify-otp", json={"email": email, "otp": OTP, "password": PW, "confirm_password": PW},
                             headers={"host": "truckerp.me", "Cookie": f"{COOKIE_DRAFT}={draft}"})


@pytest.mark.asyncio
@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
async def test_signup_keeps_the_package_starts_the_trial_after_provisioning_and_expiry_is_observed_only():
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import PlatformSubscription, PlatformTenant
    from tests.test_first_signup_end_to_end import _admin_url

    sfx = uuid.uuid4().hex[:8]
    slug, email = f"sg{sfx}", f"sg_{sfx}@example.com"
    h = {"host": f"{slug}.truckerp.me"}
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
            before = datetime.now(timezone.utc)
            v = await _signup(ac, slug, email, "PRO")
            assert v.status_code == 200, v.text
            async with AsyncSessionLocal() as db:
                t = (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug))).scalar_one()
                subs = (await db.execute(select(PlatformSubscription).where(PlatformSubscription.tenant_id == t.id))).scalars().all()
            assert len(subs) == 1
            s = subs[0]
            assert s.package_code == "PRO" and s.status == "TRIAL_ACTIVE"                       # intent kept; no paid term started
            assert s.trial_started_at >= before and s.trial_ends_at - s.trial_started_at == timedelta(days=ss.TRIAL_DAYS)
            if t.provisioned_at is not None:
                assert s.trial_started_at >= t.provisioned_at                                 # clock starts after the database exists

            ac.cookies.clear()
            assert (await ac.post("/api/v1/auth/login", json={"email": email, "password": PW}, headers=h)).status_code == 200
            me = (await ac.get("/api/v1/auth/me", headers=h)).json()
            assert me["subscription"]["package_code"] == "PRO" and me["subscription"]["trial_days_left"] == ss.TRIAL_DAYS
            assert me["subscription"]["trial_expired"] is False

            # trial in the past: reported as expired, but NOTHING is restricted yet (observation only)
            async with AsyncSessionLocal() as db:
                await db.execute(update(PlatformSubscription).where(PlatformSubscription.tenant_id == t.id)
                                 .values(trial_ends_at=datetime.now(timezone.utc) - timedelta(days=1)))
                await db.commit()
            me = (await ac.get("/api/v1/auth/me", headers=h)).json()
            assert me["subscription"]["trial_expired"] is True and me["access_mode"] == "full"
            assert (await ac.get("/api/v1/loads", headers=h)).status_code == 200
            assert (await ac.get("/api/v1/people", headers=h)).status_code == 200            # entitlement-gated route still open

            # one rule everywhere: an OLDER row with a HIGHER id must not win (the feature checks used to pick by id)
            async with AsyncSessionLocal() as db:
                await db.execute(text("insert into platform_subscriptions (tenant_id, plan, status, created_at, updated_at) "
                                      "values (:t, 'TRIAL', 'CANCELLED', now() - interval '30 days', now() - interval '30 days')"), {"t": t.id})
                await db.commit()
                cur = await ss.current_subscription(db, t.id)
            assert cur.id == s.id and cur.status == "TRIAL_ACTIVE"
            assert (await ac.get("/api/v1/people", headers=h)).status_code == 200            # feature check agrees with the gate
            assert (await ac.get("/api/v1/auth/me", headers=h)).json()["access_mode"] == "full"
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()


@pytest.mark.asyncio
@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
async def test_a_failed_creation_leaves_no_subscription_and_no_trial():
    from fastapi import HTTPException
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import PlatformTenant

    sfx = uuid.uuid4().hex[:8]
    slug, email = f"sf{sfx}", f"sf_{sfx}@example.com"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        with patch("app.services.workspace_bootstrap.provision_tenant_db",
                   AsyncMock(side_effect=HTTPException(status_code=500, detail="Provisioning failed: simulated"))):
            v = await _signup(ac, slug, email, "BASIC")
        assert v.status_code >= 400
    async with AsyncSessionLocal() as db:
        assert await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug)) is None   # rolled back: no trial consumed


# ---- Billing → Overview: one set of queries for many companies must equal the one-company functions ------------------------------------
@pytest.mark.asyncio
@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
async def test_views_for_tenants_equals_view_for_tenant_for_every_company():
    """views_for_tenants() is the batch twin of view_for_tenant(). Their orderings (newest created_at, then highest id; newest grant
    start, then highest id) must stay identical: if either changes, both must change together."""
    from sqlalchemy import delete
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformSubscription, PlatformTenant, SubscriptionGrant
    from app.services.subscription_state import view_for_tenant, views_for_tenants

    sfx = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    made: list[int] = []
    async with AsyncSessionLocal() as db:
        for i in range(4):
            t = PlatformTenant(name=f"Equality Freight {i} {sfx}", slug=f"eq{i}{sfx}", status="ACTIVE")
            db.add(t)
            await db.flush()
            made.append(t.id)
        a, b, c, d = made
        # a: no subscription, no grant
        # b: two subscriptions with the SAME created_at (tie broken by id) and one OLDER row inserted later (higher id)
        for status_, created in (("TRIAL_ACTIVE", now), ("CANCELLED", now), ("ACTIVE", now - timedelta(days=30))):
            db.add(PlatformSubscription(tenant_id=b, plan="TRIAL", status=status_, created_at=created, updated_at=created,
                                        trial_ends_at=now + timedelta(days=9), package_code="PRO"))
        # c: a trial plus several grants: revoked (newer), future-dated, and two active ones with different starts
        db.add(PlatformSubscription(tenant_id=c, plan="TRIAL", status="TRIAL_ACTIVE", created_at=now, updated_at=now,
                                    trial_ends_at=now - timedelta(days=2), package_code="BASIC"))
        await db.flush()
        for start, revoked in ((now - timedelta(days=5), None), (now - timedelta(days=2), None), (now - timedelta(days=1), now),
                               (now + timedelta(days=3), None)):
            db.add(SubscriptionGrant(tenant_id=c, kind="INTERNAL_NON_BILLABLE", reason="equality test grant", starts_at=start,
                                     review_by=date.today() + timedelta(days=100), granted_by="test", created_at=now, revoked_at=revoked))
        # d: a grant but no subscription row
        db.add(SubscriptionGrant(tenant_id=d, kind="INTERNAL_NON_BILLABLE", reason="equality test grant", starts_at=now - timedelta(days=1),
                                 review_by=date.today() + timedelta(days=50), granted_by="test", created_at=now))
        await db.commit()
    try:
        async with AsyncSessionLocal() as db:
            all_ids = [t for (t,) in (await db.execute(select(PlatformTenant.id))).all()]
            batch = await views_for_tenants(db, all_ids)
            assert set(batch) == set(all_ids) and set(made) <= set(all_ids)
            for tid in all_ids:
                assert batch[tid] == await view_for_tenant(db, tid), tid
            assert await views_for_tenants(db, []) == {}
            assert batch[a]["exists"] is False and batch[a]["billing_state"] == "none"
            assert batch[b]["status"] in ("TRIAL_ACTIVE", "CANCELLED")      # newest created_at wins, never the older ACTIVE row
            assert batch[b]["status"] != "ACTIVE"
            assert batch[c]["billing_state"] == "internal" and batch[c]["trial_expired"] is True
            assert batch[d]["billing_state"] == "internal" and batch[d]["exists"] is False
    finally:
        async with AsyncSessionLocal() as db:
            await db.execute(delete(SubscriptionGrant).where(SubscriptionGrant.tenant_id.in_(made)))
            await db.execute(delete(PlatformSubscription).where(PlatformSubscription.tenant_id.in_(made)))
            await db.execute(delete(PlatformTenant).where(PlatformTenant.id.in_(made)))
            await db.commit()
