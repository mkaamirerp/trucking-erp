"""Billing account numbers and the Billing → Overview list (owner 2026-12-15). The format test needs no database; the route tests
create Platform admins and run on the throwaway database only."""
from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import httpx
import pytest

from app.services.account_number import account_number

ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"


def test_account_number_is_T_plus_five_digits_and_fixed():
    assert account_number(1) == "T00001"
    assert account_number(12) == "T00012"
    assert account_number(99999) == "T99999"
    assert account_number("7") == "T00007"
    assert account_number(123456) == "T123456"          # grows only past 99,999 companies; never truncated
    assert len({account_number(i) for i in range(1, 2000)}) == 1999   # unique per company id


def test_account_no_is_on_the_tenant_schema_and_not_a_stored_column():
    from app.models.platform import PlatformTenant
    from app.schemas.platform import PlatformTenantOut
    assert PlatformTenantOut(id=3, name="Northline Freight", slug="northline", status="ACTIVE").model_dump()["account_no"] == "T00003"
    assert "account_no" not in {c.name for c in PlatformTenant.__table__.columns}


async def _admin(super_admin: bool):
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformUser
    from app.models.platform_admin import PlatformAdmin
    from app.services.platform_admin_session import COOKIE_NAME, issue_session_token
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
    return {"Cookie": f"{COOKIE_NAME}={issue_session_token(a)}"}


@pytest.fixture
async def client():
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import BillingAuditEvent, SubscriptionGrant
    from sqlalchemy import delete

    async def wipe():
        async with AsyncSessionLocal() as db:
            await db.execute(delete(SubscriptionGrant))
            await db.execute(delete(BillingAuditEvent))
            await db.commit()
    await wipe()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"host": "truckerp.me"}) as ac:
        yield ac
    await wipe()


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_accounts_list_needs_a_platform_session_and_lists_every_company(client):
    assert (await client.get("/api/v1/platform/billing/accounts")).status_code == 401
    assert (await client.get("/api/v1/platform/billing/accounts", headers={"Cookie": "platform_admin_session=forged"})).status_code == 401
    staff = await _admin(False)
    r = await client.get("/api/v1/platform/billing/accounts", headers=staff)          # read-only: any Platform admin
    assert r.status_code == 200
    rows = r.json()
    assert rows and all(set(x) == {"tenant_id", "account_no", "name", "slug", "subscription"} for x in rows)
    assert all(x["account_no"] == account_number(x["tenant_id"]) for x in rows)
    assert all({"billing_state", "package_code", "trial_ends_at", "internal_grant"} <= set(x["subscription"]) for x in rows)
    tenants = (await client.get("/api/v1/platform/tenants", headers=staff)).json()
    assert sorted(x["tenant_id"] for x in rows) == sorted(t["id"] for t in tenants)   # every company, none missing
    assert (await client.post("/api/v1/platform/billing/accounts", headers=staff)).status_code == 405   # read-only


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_account_no_is_in_the_tenant_list_tenant_detail_and_billing_account(client):
    staff = await _admin(False)
    tenants = (await client.get("/api/v1/platform/tenants", headers=staff)).json()
    assert tenants and all(t["account_no"] == account_number(t["id"]) for t in tenants)
    t = tenants[0]
    assert (await client.get(f"/api/v1/platform/tenants/{t['id']}", headers=staff)).json()["account_no"] == account_number(t["id"])
    b = (await client.get(f"/api/v1/platform/billing/tenants/{t['id']}", headers=staff)).json()
    assert b["account_no"] == account_number(t["id"]) and b["slug"] == t["slug"] and b["name"] == t["name"] and b["tenant_id"] == t["id"]
    assert (await client.get("/api/v1/platform/billing/tenants/999999999", headers=staff)).status_code == 404


@pytest.mark.skipif(not ISOLATED, reason="throwaway database only")
@pytest.mark.asyncio
async def test_a_grant_shows_in_the_overview_and_only_the_owner_can_change_it(client):
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    owner, staff = await _admin(True), await _admin(False)
    async with AsyncSessionLocal() as db:
        tid = int(await db.scalar(select(PlatformTenant.id).order_by(PlatformTenant.id).limit(1)))
    review = (date.today() + timedelta(days=200)).isoformat()
    body = {"reason": "TruckERP demo company for sales and testing", "review_by": review}
    assert (await client.post(f"/api/v1/platform/billing/tenants/{tid}/grants", headers=staff, json=body)).status_code == 403   # can view, cannot add
    g = await client.post(f"/api/v1/platform/billing/tenants/{tid}/grants", headers=owner, json=body)
    assert g.status_code == 201
    row = next(x for x in (await client.get("/api/v1/platform/billing/accounts", headers=staff)).json() if x["tenant_id"] == tid)
    assert row["subscription"]["billing_state"] == "internal" and row["subscription"]["internal_grant"]["review_by"] == review
    assert (await client.post(f"/api/v1/platform/billing/tenants/{tid}/grants/{g.json()['id']}/revoke", headers=staff,
                              json={"reason": "not allowed"})).status_code == 403                                                  # cannot revoke
    assert (await client.get(f"/api/v1/platform/billing/tenants/{tid}", headers=staff)).status_code == 200                        # can view
