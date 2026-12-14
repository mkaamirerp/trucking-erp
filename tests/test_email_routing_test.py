"""Test department routing (owner 2026-12-14), throwaway group: ``tools/run_tests.sh --throwaway tests/test_email_routing_test.py``.

REAL: tenant schema from the migrations, resolve_mailbox, queue_department_email, the worker, the delivery history, the router's
admin guard. SIMULATED: Google (httpx.MockTransport), the company-profile read. No real mail is sent anywhere."""
from __future__ import annotations

import json
from email import message_from_bytes
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.email_send import mailbox_setup as ms, routing_test as rt, worker as wk
from app.services.email_send.requests import Recipient, create_request
from tests.test_email_oauth_cycle import (  # noqa: F401  (fixtures and helpers shared with the OAuth cycle tests)
    DISPATCH, MAIN, MASTER_KEY, PAYROLL, T, T2, USER, Providers, configured, connect, db, one, pytestmark, rows, scratch_db,
)

TO = "second.account@example.org"


@pytest.fixture(autouse=True)
def wired(db, monkeypatch):  # noqa: F811
    async def own_session(_tenant_id):
        yield db
    monkeypatch.setattr("app.services.email_send.department.open_tenant_session_by_id", own_session)

    async def profile(_tenant_id, strict=False):
        return SimpleNamespace(legal_name="Northline Freight Ltd.")
    monkeypatch.setattr("app.services.company_profile.fetch_company_profile", profile)


async def setup_accounts(db):  # noqa: F811
    prov, store = Providers(), ms.LocalCredentialStore()
    await connect(db, prov, store, "google", MAIN, "RT-main", master=True)
    await connect(db, prov, store, "google", PAYROLL, "RT-pay", depts=["hr", "payroll"])
    await connect(db, prov, store, "google", DISPATCH, "RT-disp", depts=["dispatch"])
    prov.sent.clear()
    return prov, store


async def go(db, prov, store, dept, to=TO, tenant=T):  # noqa: F811
    p = await rt.preview(db, tenant, dept)
    out = await rt.send_test(db, tenant, USER, dept, to, p.fingerprint)
    await wk.run_once(db, tenant, "w-1", store, payload_master=MASTER_KEY, oauth_factory=prov.factory())
    return out


@pytest.mark.asyncio
async def test_preview_resolves_each_of_the_six_departments_with_the_one_routing_engine(db):
    await setup_accounts(db)
    got = {d: (await rt.preview(db, T, d)) for d in rt.DEPARTMENTS}
    assert {d: p.sender for d, p in got.items()} == {"hr": PAYROLL, "payroll": PAYROLL, "dispatch": DISPATCH, "accounting": MAIN, "management": MAIN, "general": MAIN}
    assert got["hr"].reason_code == "department_account" and got["accounting"].reason_code == "master_no_account"
    assert all(p.can_send for p in got.values())


@pytest.mark.asyncio
async def test_onboarding_and_unknown_departments_are_refused_and_recipient_is_validated(db):
    await setup_accounts(db)
    for bad in ("onboarding", "finance", ""):
        with pytest.raises(rt.RoutingTestError) as e:
            await rt.preview(db, T, bad)
        assert e.value.code == "unknown_department"
    p = await rt.preview(db, T, "hr")
    for to in ("", "not-an-address", "a@b.com, c@d.com", "x@y"):
        with pytest.raises(rt.RoutingTestError) as e:
            await rt.send_test(db, T, USER, "hr", to, p.fingerprint)
        assert e.value.code == "bad_recipient"


@pytest.mark.asyncio
async def test_each_department_sends_from_its_resolved_sender_and_the_message_says_so(db):
    prov, store = await setup_accounts(db)
    expect = {"hr": PAYROLL, "payroll": PAYROLL, "dispatch": DISPATCH, "accounting": MAIN, "management": MAIN, "general": MAIN}
    for dept, sender in expect.items():
        out = await go(db, prov, store, dept)
        msg = message_from_bytes(prov.sent[-1]["raw"])
        label = rt._label(dept)
        assert prov.sent[-1]["account"] == sender and msg["From"].endswith(f"<{sender}>") and msg["To"] == TO
        assert str(__import__("email.header", fromlist=["make_header"]).make_header(__import__("email.header", fromlist=["decode_header"]).decode_header(msg["Subject"]))) == f"[TruckERP Routing Test] {label} – No action required"
        body = msg.get_payload(decode=True).decode() if not msg.is_multipart() else "".join(
            p.get_payload(decode=True).decode() for p in msg.walk() if p.get_content_type() == "text/plain")
        for needle in ("Northline Freight Ltd.", f"Department: {label}", f"Sent from: {sender}", "Routing reason:", "No business transaction was created"):
            assert needle in body, (dept, needle)
        st = await rt.status(db, T, out["request_id"])
        assert st["state"] == "accepted" and st["accepted"] and st["delivery_confirmed"] is False and st["sender"] == sender
        assert await one(db, "SELECT module FROM email_send_requests WHERE id=:i", i=out["request_id"]) == dept


@pytest.mark.asyncio
async def test_disabled_department_account_falls_back_to_master_and_failed_one_holds(db):
    prov, store = await setup_accounts(db)
    disp = await one(db, "SELECT id FROM tenant_email_mailboxes WHERE email_address=:a", a=DISPATCH)
    await ms.set_enabled(db, T, disp, False)
    p = await rt.preview(db, T, "dispatch")
    assert (p.sender, p.reason_code, p.can_send) == (MAIN, "master_disabled", True)
    await ms.set_enabled(db, T, disp, True)
    await db.execute(__import__("sqlalchemy").text("UPDATE mailbox_connections SET health='failed' WHERE mailbox_id=:m"), {"m": disp}); await db.commit()
    p = await rt.preview(db, T, "dispatch")
    assert (p.sender, p.reason_code, p.can_send) == (None, "account_on_hold", False)
    with pytest.raises(rt.RoutingTestError) as e:               # held mail never switches to the master and nothing is queued
        await rt.send_test(db, T, USER, "dispatch", TO, p.fingerprint)
    assert e.value.code == "cannot_send"
    assert await one(db, "SELECT count(*) FROM email_send_requests WHERE source_type='routing_test'") == 0
    assert prov.sent == []


@pytest.mark.asyncio
async def test_no_mailbox_and_paused_company_cannot_send(db):
    p = await rt.preview(db, T, "general")
    assert (p.can_send, p.reason_code) == (False, "no_mailbox")
    prov, store = await setup_accounts(db)
    await db.execute(__import__("sqlalchemy").text("INSERT INTO tenant_email_settings (tenant_id, tenant_mail_paused) VALUES (:t, true) ON CONFLICT (tenant_id) DO UPDATE SET tenant_mail_paused=true"), {"t": T}); await db.commit()
    p = await rt.preview(db, T, "hr")
    assert (p.can_send, p.reason_code) == (False, "tenant_paused")


@pytest.mark.asyncio
async def test_sender_change_after_preview_requires_a_fresh_confirmation(db):
    prov, store = await setup_accounts(db)
    seen = await rt.preview(db, T, "hr")
    assert seen.sender == PAYROLL
    pay = await one(db, "SELECT id FROM tenant_email_mailboxes WHERE email_address=:a", a=PAYROLL)
    await ms.set_enabled(db, T, pay, False)                      # HR now falls back to the master
    with pytest.raises(rt.RoutingTestError) as e:
        await rt.send_test(db, T, USER, "hr", TO, seen.fingerprint)
    assert e.value.code == "routing_changed" and e.value.extra["preview"]["sender"] == MAIN
    assert await one(db, "SELECT count(*) FROM email_send_requests WHERE source_type='routing_test'") == 0 and prov.sent == []
    out = await rt.send_test(db, T, USER, "hr", TO, e.value.extra["preview"]["fingerprint"])   # confirmed against the refreshed preview
    assert out["sender"] == MAIN


@pytest.mark.asyncio
async def test_rate_limit_is_per_company_counts_only_routing_tests_and_never_limits_business_email(db):
    prov, store = await setup_accounts(db)
    for _ in range(10):
        await rt.send_test(db, T, USER, "general", TO, (await rt.preview(db, T, "general")).fingerprint)
    with pytest.raises(rt.RoutingTestError) as e:
        await rt.send_test(db, T, USER, "general", TO, (await rt.preview(db, T, "general")).fingerprint)
    assert e.value.code == "rate_limited" and "10 per minute" in str(e.value)
    assert (await rt.preview(db, T2, "general")).can_send is False                   # T2 has no account; its own counter is empty
    # business email is never counted or blocked by the routing-test limit
    rid = await create_request(db, tenant_id=T, module="payroll", business_event_key="biz-1", source_module="payroll", source_type="statement", source_id="1",
                               template_key="settlement_statement", params={"name": "Maria Santos", "period": "Dec 1-15", "link_url": "https://app.example/s/1"},
                               recipients=[Recipient("to", "maria.santos@example.org")], actor_user_id=USER)
    assert await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=rid) == "queued"


@pytest.mark.asyncio
async def test_hourly_limit_is_30(db, monkeypatch):
    prov, store = await setup_accounts(db)
    monkeypatch.setattr(rt, "WINDOWS", tuple(w for w in rt.WINDOWS if w[2] == "hour"))      # created_at is immutable, so isolate the hourly window
    assert rt.WINDOWS == ((3600, 30, "hour"),)
    for _ in range(30):
        await rt.send_test(db, T, USER, "general", TO, (await rt.preview(db, T, "general")).fingerprint)
    with pytest.raises(rt.RoutingTestError) as e:
        await rt.send_test(db, T, USER, "general", TO, (await rt.preview(db, T, "general")).fingerprint)
    assert e.value.code == "rate_limited" and "30 per hour" in str(e.value)


@pytest.mark.asyncio
async def test_no_business_records_or_assignments_change(db):
    prov, store = await setup_accounts(db)
    snap = "SELECT (SELECT count(*) FROM tenant_email_mailboxes),(SELECT count(*) FROM mailbox_module_routes),(SELECT count(*) FROM mailbox_connections),(SELECT count(*) FROM mailbox_connection_configs),(SELECT count(*) FROM people),(SELECT count(*) FROM person_applications)"
    before = tuple((await rows(db, snap))[0])
    routes = await rows(db, "SELECT module, mailbox_id FROM mailbox_module_routes ORDER BY module")
    for d in rt.DEPARTMENTS:
        await go(db, prov, store, d)
    assert tuple((await rows(db, snap))[0]) == before and await rows(db, "SELECT module, mailbox_id FROM mailbox_module_routes ORDER BY module") == routes
    assert await one(db, "SELECT count(DISTINCT source_type) FROM email_send_requests WHERE tenant_id=:t AND source_type='routing_test'", t=T) == 1
    assert await one(db, "SELECT bool_or(required) FROM email_send_requests WHERE source_type='routing_test'") is False   # never in the business Action Required list


@pytest.mark.asyncio
async def test_tenant_isolation(db):
    prov, store = await setup_accounts(db)
    out = await go(db, prov, store, "hr")
    with pytest.raises(rt.RoutingTestError) as e:
        await rt.status(db, T2, out["request_id"])
    assert e.value.code == "not_found" and await rt.recent(db, T2) == [] and len(await rt.recent(db, T)) == 1


@pytest.mark.asyncio
async def test_failure_is_visible_with_the_worker_outcome_until_a_later_test_of_that_department_is_accepted(db):
    prov, store = await setup_accounts(db)
    prov.send_status[PAYROLL] = 403
    first = await go(db, prov, store, "payroll")
    st = await rt.status(db, T, first["request_id"])
    assert st["state"] == "rejected" and st["failed"] and not st["accepted"] and st["delivery_confirmed"] is False and st["error"]
    items = await rt.recent(db, T)
    assert items[0]["failed"] and not items[0]["resolved"]
    del prov.send_status[PAYROLL]
    second = await go(db, prov, store, "payroll")
    assert (await rt.status(db, T, second["request_id"]))["accepted"]
    by_id = {i["request_id"]: i for i in await rt.recent(db, T)}
    assert by_id[first["request_id"]]["resolved"] is True and by_id[second["request_id"]]["resolved"] is False


def test_only_administrators_may_use_the_endpoints():
    from app.routers.email_send import _admin
    with pytest.raises(HTTPException) as e:
        _admin(SimpleNamespace(role="DRIVER"))
    assert e.value.status_code == 403
    paths = {(m, r.path) for r in __import__("app.routers.email_send", fromlist=["router"]).router.routes for m in getattr(r, "methods", [])}
    for m, p in (("GET", "/api/v1/email/routing-test/preview"), ("POST", "/api/v1/email/routing-test"), ("GET", "/api/v1/email/routing-test/recent"), ("GET", "/api/v1/email/routing-test/{request_id}")):
        assert (m, p) in paths
