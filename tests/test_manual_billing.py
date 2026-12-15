"""Manual billing (owner 2026-12-15): amounts, invoices, payments, allocation, reversal, trial extension, the access gate and authorization.
Amount tests are pure. The flow tests use the throwaway database and drive the real routes."""
from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import delete, select, text

from app.services import manual_billing as mb

ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"
needs_db = pytest.mark.skipif(not ISOLATED, reason="throwaway database only (writes Platform tables)")
BASE = "/api/v1/platform/billing"


# ---- pure ------------------------------------------------------------------------------------------------------------------------
def test_amounts_percent_then_fixed_discount_then_tax_on_the_net():
    a = mb.amounts(10000, 1000, 500, 1300)          # $100.00, 10% off, $5 off, 13% tax
    assert (a.base_cents, a.discount_cents, a.net_cents, a.tax_cents, a.total_cents) == (10000, 1500, 8500, 1105, 9605)
    assert mb.amounts(4900, 0, 0, 0).total_cents == 4900
    z = mb.amounts(1000, 10000, 0, 1300)             # 100% off: free, no tax
    assert (z.net_cents, z.tax_cents, z.total_cents) == (0, 0, 0)
    assert mb.amounts(1000, 0, 99999, 0).net_cents == 0   # a fixed discount never takes it below zero
    assert mb.amounts(333, 0, 0, 1300).tax_cents == 43    # 43.29 rounds to 43


def test_period_end_clamps_to_month_end_and_is_exclusive():
    assert mb.period_end(date(2026, 1, 31), "MONTHLY") == date(2026, 2, 28)
    assert mb.period_end(date(2027, 12, 15), "MONTHLY") == date(2028, 1, 15)
    assert mb.period_end(date(2028, 2, 29), "ANNUAL") == date(2029, 2, 28)


def test_the_two_grace_constants_agree():
    from app.services.subscription_state import PAYMENT_GRACE_DAYS
    assert PAYMENT_GRACE_DAYS == mb.GRACE_DAYS


# ---- throwaway database -----------------------------------------------------------------------------------------------------------
async def _setup(owner=True, trial_days_left=5, status="TRIAL_ACTIVE"):
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformSubscription, PlatformTenant
    from tests.test_billing_catalogue import _admin
    sfx = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        t = PlatformTenant(name=f"Crossbay Logistics {sfx}", slug=f"cb{sfx}", status="ACTIVE", db_status="READY")
        db.add(t)
        await db.flush()
        db.add(PlatformSubscription(tenant_id=t.id, plan="TRIAL", status=status, created_at=now, updated_at=now,
                                    trial_started_at=now - timedelta(days=9), trial_ends_at=now + timedelta(days=trial_days_left), package_code="BASIC"))
        await db.commit()
        tid = t.id
    _, tok = await _admin(owner)
    return tid, tok


@pytest.fixture
async def client():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"host": "truckerp.me"}) as ac:
        yield ac


def _ck(tok):
    from app.services.platform_admin_session import COOKIE_NAME
    return {"Cookie": f"{COOKIE_NAME}={tok}"}


TERMS = {"package_code": "BASIC", "billing_interval": "MONTHLY", "units": 3, "seats": 2, "custom_price_cents": 12500, "discount_percent": 10,
         "discount_cents": 0, "tax_rate_percent": 0, "reason": "Small fleet, agreed by phone"}


@needs_db
@pytest.mark.asyncio
async def test_full_manual_flow_terms_activate_invoice_pay_renew_reverse(client):
    tid, tok = await _setup()
    h = _ck(tok)
    assert (await client.get(f"{BASE}/tenants/{tid}/account")).status_code == 401
    # activation needs agreed terms first
    r = await client.post(f"{BASE}/tenants/{tid}/activate", headers=h, json={"reason": "Signed up by phone"})
    assert r.status_code == 409
    # custom price + 10% discount, with a quote before saving
    q = (await client.post(f"{BASE}/tenants/{tid}/quote", headers=h, json=TERMS)).json()
    assert (q["base_cents"], q["discount_cents"], q["total_cents"]) == (12500, 1250, 11250)
    assert (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json=TERMS)).status_code == 201
    r = await client.post(f"{BASE}/tenants/{tid}/activate", headers=h, json={"reason": "Agreed price 125/month", "due_days": 7})
    assert r.status_code == 200, r.text
    inv1 = r.json()["first_invoice"]
    assert inv1["total_cents"] == 11250 and inv1["status"] == "ISSUED" and inv1["invoice_no"].startswith("INV-")
    assert [l["amount_cents"] for l in inv1["lines"]] == [12500, -1250]
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["subscription"]["status"] == "ACTIVE" and acc["balance_due_cents"] == 11250
    assert acc["subscription"]["access_through"] == inv1["due_on"]                     # covered until the first invoice is due
    assert (await client.post(f"{BASE}/tenants/{tid}/activate", headers=h, json={"reason": "again please"})).status_code == 409

    # part payment, then the rest: the invoice is paid and access runs to the end of the period
    k1, k2 = uuid.uuid4().hex, uuid.uuid4().hex
    p1 = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "ETRANSFER", "amount_cents": 5000, "received_on": date.today().isoformat(),
                                                                              "payer": "Crossbay Logistics", "reference": "CA4F9K2M", "idempotency_key": k1})
    assert p1.status_code == 201 and p1.json()["allocated_cents"] == 5000
    assert (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["balance_due_cents"] == 6250
    dup = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "ETRANSFER", "amount_cents": 5000, "received_on": date.today().isoformat(), "idempotency_key": k1})
    assert dup.json()["duplicate_submit"] is True                                       # the same submit twice records nothing new
    p2 = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "CASH", "amount_cents": 7000, "received_on": date.today().isoformat(), "idempotency_key": k2})
    j = p2.json()
    assert j["allocated_cents"] == 6250 and j["credit_cents"] == 750                    # $7.50 left over is credit
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["invoices"][0]["status"] == "PAID" and acc["balance_due_cents"] == 0 and acc["credit_cents"] == 750
    assert acc["subscription"]["access_through"] == inv1["period_end"] and acc["subscription"]["billing_state"] == "paid"

    # next month's invoice: the $7.50 credit pays part of it by itself
    inv2 = (await client.post(f"{BASE}/tenants/{tid}/invoices", headers=h, json={})).json()
    assert inv2["period_start"] == inv1["period_end"] and inv2["paid_cents"] == 750 and inv2["due_cents"] == 10500 and inv2["status"] == "ISSUED"
    assert (await client.post(f"{BASE}/tenants/{tid}/invoices", headers=h, json={"period_start": inv2["period_start"]})).status_code == 409   # no duplicates
    assert (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["subscription"]["access_through"] == inv1["period_end"]   # unchanged until paid

    # reversing the cash payment reopens invoice 1 and takes access back
    rev = await client.post(f"{BASE}/payments/{p2.json()['payment']['id']}/reverse", headers=h, json={"reason": "Cheque bounced"})
    assert rev.status_code == 200 and rev.json()["kind"] == "REVERSAL"
    assert (await client.post(f"{BASE}/payments/{p2.json()['payment']['id']}/reverse", headers=h, json={"reason": "twice please"})).status_code == 409
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert {i["invoice_no"]: i["status"] for i in acc["invoices"]}[inv1["invoice_no"]] == "ISSUED"
    assert acc["subscription"]["access_through"] == inv1["due_on"]

    # an invoice with money on it cannot be voided; an unpaid one can, with a reason
    assert (await client.post(f"{BASE}/invoices/{inv1['id']}/void", headers=h, json={"reason": "wrong amount"})).status_code == 409
    from app.core.database import AsyncSessionLocal
    from app.models.platform import BillingAuditEvent
    async with AsyncSessionLocal() as db:
        actions = [a for (a,) in (await db.execute(select(BillingAuditEvent.action).where(BillingAuditEvent.tenant_id == tid).order_by(BillingAuditEvent.id))).all()]
    for expected in ("terms.set", "subscription.activated", "invoice.issued", "payment.recorded", "payment.reversed"):
        assert expected in actions, actions


@needs_db
@pytest.mark.asyncio
async def test_catalogue_price_discount_and_extra_trucks_and_a_missing_price_list(client):
    tid, tok = await _setup()
    h = _ck(tok)
    body = {**TERMS, "custom_price_cents": None, "units": 8, "seats": 4, "discount_percent": 0}
    assert (await client.post(f"{BASE}/tenants/{tid}/quote", headers=h, json=body)).status_code == 400    # no published price list yet
    from tests.test_billing_catalogue import LINES
    v = (await client.post(f"{BASE}/catalogue/versions", headers=h, json={"trial_days": 14, "lines": LINES})).json()
    await client.post(f"{BASE}/catalogue/versions/{v['id']}/publish", headers=h, json={"reason": "launch price list"})
    q = (await client.post(f"{BASE}/tenants/{tid}/quote", headers=h, json=body)).json()
    assert q["base_cents"] == 14900 + 3 * 2500 + 2 * 1500 and q["price_source"] == "CATALOGUE"         # 5 trucks + 2 seats included
    annual = (await client.post(f"{BASE}/tenants/{tid}/quote", headers=h, json={**body, "billing_interval": "ANNUAL"})).json()
    assert annual["base_cents"] == 149000 + 12 * (3 * 2500 + 2 * 1500)
    ent = await client.post(f"{BASE}/tenants/{tid}/quote", headers=h, json={**body, "package_code": "ENTERPRISE"})
    assert ent.status_code == 400 and "custom price" in ent.json()["detail"]                            # quote-only: needs a custom price
    saved = (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json=body)).json()
    assert saved["base_cents"] == q["base_cents"] and saved["price_source"] == "CATALOGUE"
    # a later price-list change does not touch the saved agreement
    lines2 = [dict(LINES[0], monthly_cents=99900), LINES[1], LINES[2]]
    v2 = (await client.post(f"{BASE}/catalogue/versions", headers=h, json={"trial_days": 14, "lines": lines2})).json()
    await client.post(f"{BASE}/catalogue/versions/{v2['id']}/publish", headers=h, json={"reason": "price change later"})
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["terms"]["base_cents"] == q["base_cents"]
    # every change is history, newest first
    await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json={**TERMS})
    hist = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["terms_history"]
    assert [t["price_source"] for t in hist] == ["CUSTOM", "CATALOGUE"]


@needs_db
@pytest.mark.asyncio
async def test_extend_trial_restores_an_ended_trial_and_only_trials_can_be_extended(client):
    tid, tok = await _setup(trial_days_left=-20)                    # trial ended 20 days ago, past the 7-day grace
    h = _ck(tok)
    from app.core.database import AsyncSessionLocal
    from app.services.subscription_state import current_subscription_status
    async with AsyncSessionLocal() as db:
        assert await current_subscription_status(db, tid) == "TRIAL_ENDED"
    r = await client.post(f"{BASE}/tenants/{tid}/extend-trial", headers=h, json={"days": 14, "reason": "Needs more time to try"})
    assert r.status_code == 200
    ends = datetime.fromisoformat(r.json()["trial_ends_at"].replace("Z", "+00:00"))
    assert timedelta(days=13) < ends - datetime.now(timezone.utc) <= timedelta(days=14)                # restarts from today
    async with AsyncSessionLocal() as db:
        assert await current_subscription_status(db, tid) == "TRIAL_ACTIVE"
    assert (await client.post(f"{BASE}/tenants/{tid}/extend-trial", headers=h, json={"days": 0, "reason": "zero days"})).status_code == 422
    assert (await client.post(f"{BASE}/tenants/{tid}/extend-trial", headers=h, json={"days": 5, "reason": "x"})).status_code == 422   # reason needed
    # a paying company cannot be 'extended'
    tid2, tok2 = await _setup(status="ACTIVE")
    assert (await client.post(f"{BASE}/tenants/{tid2}/extend-trial", headers=_ck(tok2), json={"days": 5, "reason": "not a trial"})).status_code == 409


@needs_db
@pytest.mark.asyncio
async def test_unpaid_active_company_is_restricted_after_the_covered_date_plus_grace_but_a_grant_or_payment_lifts_it(client):
    tid, tok = await _setup()
    h = _ck(tok)
    await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json=TERMS)
    inv = (await client.post(f"{BASE}/tenants/{tid}/activate", headers=h, json={"reason": "Agreed by phone", "due_days": 7})).json()["first_invoice"]
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformSubscription
    from app.services import billing_catalogue as bc
    from app.services.subscription_state import current_subscription_status, view_for_tenant
    today = datetime.now(timezone.utc).date()

    async def status_at(through):
        async with AsyncSessionLocal() as db:
            await db.execute(text("update platform_subscriptions set access_through = :d where tenant_id = :t"), {"d": through, "t": tid})
            await db.commit()
        async with AsyncSessionLocal() as db:
            return await current_subscription_status(db, tid), (await view_for_tenant(db, tid))["billing_state"]

    assert await status_at(today + timedelta(days=2)) == ("ACTIVE", "paid")
    assert await status_at(today - timedelta(days=3)) == ("ACTIVE", "past_due")                        # inside the 7-day grace: full access
    assert await status_at(today - timedelta(days=8)) == ("PAYMENT_OVERDUE", "payment_overdue")        # restricted
    async with AsyncSessionLocal() as db:                                                              # an internal grant always wins
        await bc.create_grant(db, tid, kind="INTERNAL_NON_BILLABLE", reason="Own test company", review_by=today + timedelta(days=30), actor="owner@truckerp.me")
        await db.commit()
        assert await current_subscription_status(db, tid) == "ACTIVE"
    # paying the invoice restores access to the end of the paid period
    async with AsyncSessionLocal() as db:
        from app.models.platform import SubscriptionGrant
        await db.execute(delete(SubscriptionGrant).where(SubscriptionGrant.tenant_id == tid))
        await db.commit()
    assert await status_at(today - timedelta(days=8)) == ("PAYMENT_OVERDUE", "payment_overdue")
    r = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "ETRANSFER", "amount_cents": inv["total_cents"], "received_on": today.isoformat(),
                                                                             "idempotency_key": uuid.uuid4().hex})
    assert r.status_code == 201
    async with AsyncSessionLocal() as db:
        assert await current_subscription_status(db, tid) == "ACTIVE"


@needs_db
@pytest.mark.asyncio
async def test_money_changes_need_the_owner_and_validation_holds(client):
    tid, owner = await _setup()
    from tests.test_billing_catalogue import _admin
    _, ops = await _admin(False)                                    # an ordinary Platform admin
    for method, path, body in (("post", f"/tenants/{tid}/terms", TERMS), ("post", f"/tenants/{tid}/activate", {"reason": "not allowed"}),
                               ("post", f"/tenants/{tid}/extend-trial", {"days": 5, "reason": "not allowed"}), ("post", f"/tenants/{tid}/invoices", {}),
                               ("post", f"/tenants/{tid}/payments", {"method": "CASH", "amount_cents": 100, "received_on": date.today().isoformat(), "idempotency_key": "k" * 10}),
                               ("put", "/seller", {"legal_name": "X"})):
        r = await getattr(client, method)(f"{BASE}{path}", headers=_ck(ops), json=body)
        assert r.status_code == 403, (path, r.status_code)
    assert (await client.get(f"{BASE}/tenants/{tid}/account", headers=_ck(ops))).status_code == 200      # reading is open to any admin
    h = _ck(owner)
    bad = {"method": "CASH", "amount_cents": 100, "received_on": date.today().isoformat(), "idempotency_key": "k" * 10}
    assert (await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={**bad, "amount_cents": 0})).status_code == 422
    assert (await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={**bad, "method": "BITCOIN"})).status_code == 422
    assert (await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={**bad, "received_on": (date.today() + timedelta(days=9)).isoformat()})).status_code == 400
    assert (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json={**TERMS, "discount_percent": 101})).status_code == 422
    assert (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json={**TERMS, "discount_cents": 99999999})).status_code == 400
    assert (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json={**TERMS, "reason": "x"})).status_code == 422
    s = await client.put(f"{BASE}/seller", headers=h, json={"legal_name": "Zayan Logistics Inc.", "address": "1 King St W, Toronto ON", "tax_number": "",
                                                               "payment_instructions": "Interac e-Transfer to billing@example.com", "invoice_footer": "Thank you"})
    assert s.status_code == 200 and s.json()["legal_name"] == "Zayan Logistics Inc."
