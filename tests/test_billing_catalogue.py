"""Platform price catalogue and grants (owner 2026-12-15): prices and trial length are set on Platform, not in code; Demo-style
internal companies get an explicit, audited, revocable grant on the company id. Throwaway database only (writes Platform tables)."""
from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import delete, select, text

ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"
pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(not ISOLATED, reason="throwaway database only (writes Platform tables)")]

LINES = [
    {"package_code": "BASIC", "offered": True, "monthly_cents": 14900, "annual_cents": 149000, "included_units": 5, "included_seats": 2,
     "extra_unit_cents": 2500, "extra_seat_cents": 1500},
    {"package_code": "PRO", "offered": True, "monthly_cents": 29900, "annual_cents": None, "included_units": 10, "included_seats": 4,
     "extra_unit_cents": 2500, "extra_seat_cents": 1500},
    {"package_code": "ENTERPRISE", "offered": True, "monthly_cents": None, "annual_cents": None, "included_units": 0, "included_seats": 0,
     "extra_unit_cents": None, "extra_seat_cents": None},
]


async def _admin(super_admin: bool) -> tuple[str, str]:
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformUser
    from app.models.platform_admin import PlatformAdmin
    from app.services.platform_admin_session import issue_session_token
    from app.utils.password import hash_password

    uid, email = str(uuid.uuid4()), f"ops_{uuid.uuid4().hex[:8]}@truckerp.me"
    async with AsyncSessionLocal() as db:
        db.add(PlatformUser(id=uid, email=email, is_email_verified=True, status="ACTIVE"))
        await db.flush()
        a = PlatformAdmin(platform_user_id=uid, email=email, password_hash=hash_password("Harbour-Lantern-2048"), is_active=True,
                          is_super_admin=super_admin)
        db.add(a)
        await db.commit()
        await db.refresh(a)
        return email, issue_session_token(a)


@pytest.fixture
async def client():
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import BillingAuditEvent, CataloguePrice, CatalogueVersion, PlatformSubscription, SubscriptionGrant

    async def wipe():
        async with AsyncSessionLocal() as db:
            await db.execute(delete(SubscriptionGrant))
            await db.execute(delete(BillingAuditEvent))
            await db.execute(text("update platform_subscriptions set catalogue_version_id = null"))
            await db.execute(delete(CataloguePrice))
            await db.execute(delete(CatalogueVersion))
            await db.commit()
    await wipe()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"host": "truckerp.me"}) as ac:
        yield ac
    await wipe()


def _ck(tok):
    from app.services.platform_admin_session import COOKIE_NAME
    return {"Cookie": f"{COOKIE_NAME}={tok}"}


async def test_no_prices_in_code_the_owner_drafts_publishes_and_a_new_version_retires_the_old(client):
    _, owner = await _admin(True)
    r = await client.get("/api/v1/public/catalogue")
    assert r.json() == {"published": False, "trial_days": 14, "currency": "CAD", "packages": []}   # nothing published, nothing priced

    assert (await client.get("/api/v1/platform/billing/catalogue")).status_code == 401              # console needs a session
    d = await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json={"trial_days": 30, "note": "Launch", "lines": LINES})
    assert d.status_code == 201, d.text
    v1 = d.json()
    assert v1["status"] == "DRAFT" and v1["version_no"] == 1 and v1["trial_days"] == 30
    assert (await client.get("/api/v1/public/catalogue")).json()["published"] is False              # a draft is not public

    assert (await client.post(f"/api/v1/platform/billing/catalogue/versions/{v1['id']}/publish", headers=_ck(owner), json={"reason": "no"})).status_code == 422
    p = await client.post(f"/api/v1/platform/billing/catalogue/versions/{v1['id']}/publish", headers=_ck(owner), json={"reason": "Launch prices for 5-10 truck fleets"})
    assert p.status_code == 200 and p.json()["status"] == "PUBLISHED"
    pub = (await client.get("/api/v1/public/catalogue")).json()
    assert pub["published"] and pub["trial_days"] == 30 and [x["package_code"] for x in pub["packages"]] == ["BASIC", "PRO", "ENTERPRISE"]
    assert pub["packages"][0]["monthly_cents"] == 14900
    assert (await client.post(f"/api/v1/platform/billing/catalogue/versions/{v1['id']}/publish", headers=_ck(owner), json={"reason": "again please"})).status_code == 409
    assert (await client.delete(f"/api/v1/platform/billing/catalogue/versions/{v1['id']}", headers=_ck(owner))).status_code == 409  # history kept

    lines2 = [dict(LINES[0], monthly_cents=15900), LINES[1], dict(LINES[2], offered=False)]
    v2 = (await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json={"trial_days": 14, "lines": lines2})).json()
    await client.post(f"/api/v1/platform/billing/catalogue/versions/{v2['id']}/publish", headers=_ck(owner), json={"reason": "Basic up $10 from February"})
    cat = (await client.get("/api/v1/platform/billing/catalogue", headers=_ck(owner))).json()
    st = {v["version_no"]: v["status"] for v in cat["versions"]}
    assert st == {1: "RETIRED", 2: "PUBLISHED"} and cat["current_version_id"] == v2["id"]
    pub = (await client.get("/api/v1/public/catalogue")).json()
    assert pub["trial_days"] == 14 and [x["package_code"] for x in pub["packages"]] == ["BASIC", "PRO"]   # not offered = hidden

    from app.core.database import AsyncSessionLocal
    from app.models.platform import BillingAuditEvent
    async with AsyncSessionLocal() as db:
        actions = [a for (a,) in (await db.execute(select(BillingAuditEvent.action).order_by(BillingAuditEvent.id))).all()]
    assert actions == ["catalogue.draft_created", "catalogue.published", "catalogue.draft_created", "catalogue.published"]


async def test_bad_drafts_are_refused_and_a_draft_can_be_deleted(client):
    _, owner = await _admin(True)
    bad = [
        {"trial_days": 0, "lines": LINES},
        {"trial_days": 91, "lines": LINES},
        {"trial_days": 14, "lines": LINES[:2]},                                                   # every paid package must be listed
        {"trial_days": 14, "lines": [dict(LINES[0], monthly_cents=-1), LINES[1], LINES[2]]},
        {"trial_days": 14, "lines": [dict(LINES[0], monthly_cents=None), LINES[1], LINES[2]]},    # offered Basic needs a price
        {"trial_days": 14, "lines": [LINES[0], LINES[0], LINES[2]]},
    ]
    for body in bad:
        r = await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json=body)
        assert r.status_code == 422, (body, r.text)
    v = (await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json={"trial_days": 14, "lines": LINES})).json()
    assert (await client.delete(f"/api/v1/platform/billing/catalogue/versions/{v['id']}", headers=_ck(owner))).status_code == 204
    assert (await client.get("/api/v1/platform/billing/catalogue", headers=_ck(owner))).json()["versions"] == []


async def test_only_the_platform_owner_may_change_prices_or_grants(client):
    _, owner = await _admin(True)
    _, staff = await _admin(False)
    assert (await client.get("/api/v1/platform/billing/catalogue", headers=_ck(staff))).status_code == 200      # may look
    assert (await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(staff), json={"trial_days": 14, "lines": LINES})).status_code == 403
    v = (await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json={"trial_days": 14, "lines": LINES})).json()
    assert (await client.post(f"/api/v1/platform/billing/catalogue/versions/{v['id']}/publish", headers=_ck(staff), json={"reason": "sneaky publish"})).status_code == 403
    assert (await client.delete(f"/api/v1/platform/billing/catalogue/versions/{v['id']}", headers=_ck(staff))).status_code == 403
    tid = await _any_tenant_id()
    assert (await client.post(f"/api/v1/platform/billing/tenants/{tid}/grants", headers=_ck(staff),
                              json={"reason": "internal company", "review_by": (date.today() + timedelta(days=30)).isoformat()})).status_code == 403


async def _any_tenant_id() -> int:
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    async with AsyncSessionLocal() as db:
        tid = await db.scalar(select(PlatformTenant.id).order_by(PlatformTenant.id).limit(1))
    assert tid is not None, "the throwaway database has a seeded company"
    return int(tid)


async def test_internal_grant_is_dated_reasoned_one_at_a_time_revocable_and_shown_as_not_billed(client):
    from app.core.database import AsyncSessionLocal
    from app.services.subscription_state import view_for_tenant
    owner_email, owner = await _admin(True)
    tid = await _any_tenant_id()
    url = f"/api/v1/platform/billing/tenants/{tid}/grants"
    future = (date.today() + timedelta(days=365)).isoformat()
    assert (await client.post(url, headers=_ck(owner), json={"reason": "Demo", "review_by": future})).status_code == 422   # reason too short
    assert (await client.post(url, headers=_ck(owner), json={"reason": "TruckERP demo company", "review_by": date.today().isoformat()})).status_code == 422
    assert (await client.post(url, headers=_ck(owner), json={"reason": "TruckERP demo company", "review_by": (date.today() + timedelta(days=400)).isoformat()})).status_code == 422
    assert (await client.post(url, headers=_ck(owner), json={"kind": "FREE_FOREVER", "reason": "TruckERP demo company", "review_by": future})).status_code == 422
    g = await client.post(url, headers=_ck(owner), json={"reason": "TruckERP demo company used for sales and testing", "review_by": future})
    assert g.status_code == 201, g.text
    assert g.json()["granted_by"] == owner_email
    assert (await client.post(url, headers=_ck(owner), json={"reason": "second grant attempt", "review_by": future})).status_code == 409

    b = (await client.get(f"/api/v1/platform/billing/tenants/{tid}", headers=_ck(owner))).json()
    assert b["subscription"]["billing_state"] == "internal" and b["subscription"]["internal_grant"]["kind"] == "INTERNAL_NON_BILLABLE"
    assert [a["action"] for a in b["audit"]] == ["grant.created"]

    gid = g.json()["id"]
    assert (await client.post(f"{url}/{gid}/revoke", headers=_ck(owner), json={"reason": "x"})).status_code == 422
    r = await client.post(f"{url}/{gid}/revoke", headers=_ck(owner), json={"reason": "Demo moved to a new company"})
    assert r.status_code == 200 and r.json()["revoked_by"] == owner_email
    assert (await client.post(f"{url}/{gid}/revoke", headers=_ck(owner), json={"reason": "Demo moved to a new company"})).status_code == 409
    async with AsyncSessionLocal() as db:
        v = await view_for_tenant(db, tid)
    assert v["internal_grant"] is None and v["billing_state"] != "internal"
    assert (await client.post(f"/api/v1/platform/billing/tenants/999999999/grants", headers=_ck(owner),
                              json={"reason": "TruckERP demo company", "review_by": future})).status_code == 404


async def test_a_new_company_gets_the_published_trial_length_and_the_version_is_recorded(client):
    """The trial clock reads the published catalogue; the code default applies only when nothing is published."""
    from app.core.database import AsyncSessionLocal
    from app.services import billing_catalogue as bc
    from app.services.subscription_state import TRIAL_DAYS
    _, owner = await _admin(True)
    async with AsyncSessionLocal() as db:
        assert await bc.current_trial_days(db, TRIAL_DAYS) == (TRIAL_DAYS, None)
    v = (await client.post("/api/v1/platform/billing/catalogue/versions", headers=_ck(owner), json={"trial_days": 30, "lines": LINES})).json()
    await client.post(f"/api/v1/platform/billing/catalogue/versions/{v['id']}/publish", headers=_ck(owner), json={"reason": "Launch prices"})
    async with AsyncSessionLocal() as db:
        assert await bc.current_trial_days(db, TRIAL_DAYS) == (30, v["id"])
