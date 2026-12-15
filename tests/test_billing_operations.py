"""Billing operations (owner 2026-12-15): credit notes, cancel at period end, tax label, settings, invoice PDF, emailed invoice, the daily job
(automatic invoicing, cancellation, reminders sent once), and the Billing overview numbers. Throwaway database only (writes Platform tables)."""
from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select

ISOLATED = os.environ.get("TRUCKERP_TEST_ISOLATED") == "1"
needs_db = pytest.mark.skipif(not ISOLATED, reason="throwaway database only (writes Platform tables)")
BASE = "/api/v1/platform/billing"
TERMS = {"package_code": "PRO", "billing_interval": "MONTHLY", "units": 7, "seats": 5, "custom_price_cents": 12300, "discount_percent": 0,
         "discount_cents": 0, "tax_rate_percent": 13, "tax_label": "HST 13% (ON)", "reason": "Agreed by phone"}


@pytest.fixture
async def client():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"host": "truckerp.me"}) as ac:
        yield ac


def _ck(tok):
    from app.services.platform_admin_session import COOKIE_NAME
    return {"Cookie": f"{COOKIE_NAME}={tok}"}


async def _setup():
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformOwnerProfile, PlatformSubscription, PlatformTenant
    from tests.test_billing_catalogue import _admin
    sfx = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        o = PlatformOwnerProfile(first_name="Dana", last_name="Whitfield", email=f"dana{sfx}@atlanticreefer.example", email_normalized=f"dana{sfx}@atlanticreefer.example",
                                 phone="902-555-0148", address_street="48 Water St", address_city="Halifax", address_region="NS", address_postal_code="B3J 1A1",
                                 address_country="CA", email_verified_at=now)
        db.add(o)
        await db.flush()
        t = PlatformTenant(name=f"Atlantic Reefer {sfx}", slug=f"ar{sfx}", status="ACTIVE", db_status="READY", owner_profile_id=o.id)
        db.add(t)
        await db.flush()
        db.add(PlatformSubscription(tenant_id=t.id, plan="TRIAL", status="TRIAL_ACTIVE", created_at=now, updated_at=now, trial_started_at=now - timedelta(days=9),
                                    trial_ends_at=now + timedelta(days=5), package_code="PRO"))
        await db.commit()
        tid = t.id
    _, tok = await _admin(True)
    return tid, tok


async def _activate(client, tid, h):
    assert (await client.post(f"{BASE}/tenants/{tid}/terms", headers=h, json=TERMS)).status_code == 201
    r = await client.post(f"{BASE}/tenants/{tid}/activate", headers=h, json={"reason": "Signed by phone", "due_days": 7})
    assert r.status_code == 200, r.text
    return r.json()["first_invoice"]


@needs_db
@pytest.mark.asyncio
async def test_tax_label_credit_note_pdf_and_send(client, monkeypatch):
    tid, tok = await _setup()
    h = _ck(tok)
    inv = await _activate(client, tid, h)
    assert inv["tax_label"] == "HST 13% (ON)" and inv["total_cents"] == 13899
    sent = []

    async def fake_send(to, subject, body, **kw):
        sent.append((to, subject, kw.get("attachments")))
    monkeypatch.setattr("app.utils.email.send_email", fake_send)
    r = await client.post(f"{BASE}/invoices/{inv['id']}/send", headers=h)
    assert r.status_code == 200 and r.json()["result"] == "sent"
    assert sent and sent[0][0].endswith("@atlanticreefer.example") and sent[0][2][0][1][:4] == b"%PDF"
    again = await client.post(f"{BASE}/invoices/{inv['id']}/send", headers=h)       # Resend works every time
    assert again.json()["result"] == "sent" and len(sent) == 2
    pdf = await client.get(f"{BASE}/invoices/{inv['id']}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and pdf.headers["content-type"] == "application/pdf"
    # credit note: part, then the rest settles the invoice
    assert (await client.post(f"{BASE}/invoices/{inv['id']}/credit-note", headers=h, json={"amount_cents": 99999, "reason": "too much"})).status_code == 400
    cn = await client.post(f"{BASE}/invoices/{inv['id']}/credit-note", headers=h, json={"amount_cents": 3899, "reason": "Two days of downtime"})
    assert cn.status_code == 201 and cn.json()["credit_no"].startswith("CN-")
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["balance_due_cents"] == 10000 and acc["invoices"][0]["credited_cents"] == 3899 and acc["credit_notes"][0]["amount_cents"] == 3899
    pay = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "ETRANSFER", "amount_cents": 10000, "received_on": date.today().isoformat(),
                                                                              "idempotency_key": uuid.uuid4().hex, "email_receipt": True})
    assert pay.status_code == 201 and pay.json()["allocated_cents"] == 10000 and pay.json()["receipt_email"] == "sent"
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["invoices"][0]["status"] == "PAID" and acc["balance_due_cents"] == 0
    # reversing the payment reopens it (credit note still counts)
    assert (await client.post(f"{BASE}/payments/{pay.json()['payment']['id']}/reverse", headers=h, json={"reason": "Cheque bounced"})).status_code == 200
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["invoices"][0]["status"] == "ISSUED" and acc["balance_due_cents"] == 10000
    assert (await client.post(f"{BASE}/invoices/{inv['id']}/credit-note", headers=h, json={"amount_cents": 10000, "reason": "Goodwill, settled"})).status_code == 201
    assert (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["invoices"][0]["status"] == "PAID"


@needs_db
@pytest.mark.asyncio
async def test_cancel_at_period_end_and_the_job_closes_it(client):
    tid, tok = await _setup()
    h = _ck(tok)
    await _activate(client, tid, h)
    today = date.today()
    assert (await client.post(f"{BASE}/tenants/{tid}/cancel", headers=h, json={"cancel_on": (today - timedelta(days=1)).isoformat(), "reason": "customer asked"})).status_code == 400
    ok = await client.post(f"{BASE}/tenants/{tid}/cancel", headers=h, json={"cancel_on": (today + timedelta(days=3)).isoformat(), "reason": "Customer is closing"})
    assert ok.status_code == 200 and (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["cancel_at"] == (today + timedelta(days=3)).isoformat()
    assert (await client.post(f"{BASE}/tenants/{tid}/cancel", headers=h, json={"cancel_on": None, "reason": "changed mind"})).status_code == 200
    assert (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["cancel_at"] is None
    from app.core.database import AsyncSessionLocal
    from app.services import billing_job as job
    assert (await client.post(f"{BASE}/tenants/{tid}/cancel", headers=h, json={"cancel_on": today.isoformat(), "reason": "ends today"})).status_code == 200
    async with AsyncSessionLocal() as db:
        res = await job.run_once(db)
    assert res["cancelled"] >= 1
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["subscription"]["status"] == "CANCELLED"


@needs_db
@pytest.mark.asyncio
async def test_job_invoices_automatically_only_when_on_and_emails_once(client, monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.models.platform import Invoice
    from app.services import billing_job as job
    tid, tok = await _setup()
    h = _ck(tok)
    first = await _activate(client, tid, h)
    pay = await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "BANK", "amount_cents": first["total_cents"], "received_on": date.today().isoformat(),
                                                                              "idempotency_key": uuid.uuid4().hex})
    assert pay.status_code == 201
    # settings start OFF: a pass issues nothing and emails nothing
    s = (await client.get(f"{BASE}/settings", headers=h)).json()
    assert s["auto_invoice"] is False and s["emails_enabled"] is False
    sent = []

    async def fake_send(to, subject, body, **kw):
        sent.append(subject)
    monkeypatch.setattr("app.utils.email.send_email", fake_send)
    # move the paid period so the next invoice is due to be issued today
    async with AsyncSessionLocal() as db:
        i = await db.get(Invoice, first["id"])
        i.period_start, i.period_end = date.today() - timedelta(days=24), date.today() + timedelta(days=5)
        await db.commit()
    async with AsyncSessionLocal() as db:
        r = await job.run_once(db)
    assert r["invoiced"] == 0 and r["emails"] == {}
    on = await client.put(f"{BASE}/settings", headers=h, json={"auto_invoice": True, "invoice_lead_days": 7, "default_due_days": 7, "emails_enabled": True})
    assert on.status_code == 200
    async with AsyncSessionLocal() as db:
        r = await job.run_once(db)
    assert r["invoiced"] >= 1
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert len(acc["invoices"]) == 2 and acc["invoices"][0]["period_start"] == (date.today() + timedelta(days=5)).isoformat()
    n_first = len(sent)
    assert any("Invoice INV-" in x for x in sent)
    async with AsyncSessionLocal() as db:                         # second pass: nothing new (no second invoice on an open one, no repeat emails)
        r2 = await job.run_once(db)
    assert r2["invoiced"] == 0 and len(sent) == n_first
    kinds = {n["kind"] for n in (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()["notices"]}
    assert {"invoice", "receipt"} <= kinds


@needs_db
@pytest.mark.asyncio
async def test_overview_numbers_and_queue(client):
    tid, tok = await _setup()
    h = _ck(tok)
    await _activate(client, tid, h)
    o = await client.get(f"{BASE}/overview", headers=h)
    assert o.status_code == 200, o.text
    j = o.json()
    me = next(c for c in j["companies"] if c["tenant_id"] == tid)
    assert me["state"] == "paid" and me["package"] == "PRO" and me["balance_cents"] == 13899 and (me["units"], me["seats"]) == (7, 5)
    assert j["kpis"]["open_balance_cents"] >= 13899 and {b["key"] for b in j["aging"]} == {"current", "1-30", "31-60", "61-90", "91+"}
    assert any(q["kind"] == "seller" for q in j["queue"])        # no seller details in a fresh database
    assert (await client.get(f"{BASE}/overview")).status_code == 401


@needs_db
@pytest.mark.asyncio
async def test_payment_terms_are_honoured_before_grace_starts(client):
    """A renewal invoice with 30 days to pay keeps full access to its due date; the company is not 'past due' until then."""
    tid, tok = await _setup()
    h = _ck(tok)
    first = await _activate(client, tid, h)
    assert (await client.post(f"{BASE}/tenants/{tid}/payments", headers=h, json={"method": "BANK", "amount_cents": first["total_cents"], "received_on": date.today().isoformat(),
                                                                                "idempotency_key": uuid.uuid4().hex})).status_code == 201
    inv2 = (await client.post(f"{BASE}/tenants/{tid}/invoices", headers=h, json={"due_days": 40})).json()
    acc = (await client.get(f"{BASE}/tenants/{tid}/account", headers=h)).json()
    assert acc["subscription"]["access_through"] == inv2["due_on"] > first["period_end"]
    assert acc["subscription"]["billing_state"] == "paid"
