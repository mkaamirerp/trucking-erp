"""Department wiring check: the REAL adapter (app/services/email_send/department.py) queues every department email, the REAL worker delivers
it to a local SMTP sink, on the DISPOSABLE database. Run through ref_clones/cycle.sh. Refuses any non-private database host."""
from __future__ import annotations

import asyncio, dataclasses, ssl, sys, traceback
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
IP = Path("/home/admin/ref_clones/.valip").read_text().strip(); PW = Path("/home/admin/ref_clones/.valpw").read_text().strip()
if not IP.startswith(("172.", "10.", "192.168.")):
    sys.exit("refusing: host is not a private container address")

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.services.email_send import department as dep, mailbox_setup as ms, settings as es, worker as wk
from app.services.email_send.transport import SmtpSession
from sink import Sink

T, T_EMPTY, USER = 3001, 3002, 7
MASTER = b"disposable-test-master-key-not-secret"
R: list[tuple[str, str]] = []

def check(name, ok, detail=""):
    R.append(("PASS" if ok else "FAIL", name)); print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail and not ok else ""))

async def main():
    eng = create_async_engine(f"postgresql+asyncpg://postgres:{PW}@{IP}/emailval", pool_size=5)
    S = async_sessionmaker(eng, expire_on_commit=False)

    async def opener(tenant_id):                       # stands in for the platform lookup of the tenant database
        async with S() as s:
            yield s
    dep.open_tenant_session_by_id = opener
    sink = Sink(); store = ms.LocalCredentialStore(); ctx = ssl.create_default_context(cafile=sink.cafile)
    tf = lambda s: SmtpSession(dataclasses.replace(s, ssl_context=ctx))

    async def connect(db, address, *, master=False, depts=()):
        mb = await ms.create_mailbox(db, T, address, address, USER)
        cfg = await ms.create_candidate(db, T, mb, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user,
                                        password=sink.password, sender_address=address)
        ok, err = await ms.test_candidate(db, T, cfg, store, transport_factory=tf)
        assert ok, err
        await ms.activate(db, T, cfg, make_master=master)
        return mb

    async with S() as db:
        # 1. nothing connected: the message is stored as blocked, says why, and nothing is sent
        q0 = await dep.queue_department_email(tenant_id=T, module="hr", template_key="onboarding_invite", to="x@example.org", params={}, link_url="https://a/b",
                                              event="onboarding_invite", source_type="person_application", source_id=1, actor_system="t")
        check("1 no company email connected: blocked, with a plain reason, not 'sent'", q0.state == "blocked" and not q0.accepted_for_sending and "contact your administrator" in (q0.message or "").lower(), q0)
        # 2. master connected: every department falls to the master
        master = await connect(db, "info@zayan.example", master=True)
        jobs = [
            ("hr", "employment_offer", "daniel@example.org", {"company": "Zayan Logistics", "employee_name": "Daniel Fraser", "expires": "January 5, 2027"}, "https://a/offer?token=T1", "Your offer from Zayan Logistics", "Daniel Fraser"),
            ("hr", "compensation_rate_notice", "daniel@example.org", {"first_name": "Daniel", "previous_rate": "$0.68 per mile", "new_rate": "$0.70 per mile", "effective_date": "April 26, 2027"}, None, "Your compensation rate has been updated", "$0.70 per mile"),
            ("onboarding", "onboarding_invite", "maria@example.org", {}, "https://a/onboarding?token=T2", "Your onboarding link", "Start onboarding"),
            ("onboarding", "dl_capture_link", "maria@example.org", {}, "https://a/capture?token=T3", "Photograph your driver licence", "Photograph licence"),
            ("onboarding", "onboarding_document_request", "maria@example.org", {"subject": "Documents needed for your application", "body": "Please upload your void cheque."}, None, "Documents needed for your application", "void cheque"),
        ]
        ids = []
        for i, (mod, tpl, to, params, link, subj, needle) in enumerate(jobs):
            q = await dep.queue_department_email(tenant_id=T, module=mod, template_key=tpl, to=to, params=params, link_url=link, event=tpl,
                                                 source_type="t", source_id=100 + i, actor_system="department_check", event_unique=dep.unique())
            ids.append(q.request_id); check(f"2 {tpl}: queued from the master", q.state == "queued" and q.accepted_for_sending, q)
        for _ in range(4):
            await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        states = [r[0] for r in (await db.execute(text("SELECT state FROM email_send_requests WHERE tenant_id=:t AND id = ANY(:ids) ORDER BY id"), {"t": T, "ids": ids})).all()]
        check("2 all five were delivered (accepted) by the worker", states == ["accepted"] * 5, states)
        import email, email.policy
        def parse(m):
            e = email.message_from_bytes(m["raw"], policy=email.policy.default)
            body = e.get_body(preferencelist=("plain",)); return str(e["Subject"]), body.get_content() if body else "", str(e["From"]), str(e["Message-ID"])
        msgs = [dict(zip(("subject", "text", "from", "mid"), parse(m))) for m in sink.messages]
        for (mod, tpl, to, params, link, subj, needle) in jobs:
            m = next((x for x in msgs if x["subject"] == subj and needle in x["text"]), None)
            check(f"2 {tpl}: right subject and content, sent from the master address" , m is not None and "info@zayan.example" in m["from"] and m["mid"].endswith("@zayan.example>"), tpl)
            if link and m is not None:
                check(f"2 {tpl}: carries its link", link in m["text"])
        # 3. HR gets its own mailbox: hr mail uses it, onboarding still the master
        hr = await connect(db, "hr@zayan.example")
        await es.set_departments(db, T, hr, ["hr"], USER)
        sink.messages.clear()
        a = await dep.queue_department_email(tenant_id=T, module="hr", template_key="onboarding_invite", to="p@example.org", params={}, link_url="https://a/1", event="inv", source_type="t", source_id=1, actor_system="x", event_unique=dep.unique())
        b = await dep.queue_department_email(tenant_id=T, module="onboarding", template_key="onboarding_invite", to="p@example.org", params={}, link_url="https://a/2", event="inv", source_type="t", source_id=2, actor_system="x", event_unique=dep.unique())
        got = {r[0]: r[1] for r in (await db.execute(text("SELECT id, sender_address FROM email_send_requests WHERE id IN (:a,:b)"), {"a": a.request_id, "b": b.request_id})).all()}
        check("3 after the owner assigns HR a mailbox: HR sends from it, Onboarding still from the master", got == {a.request_id: "hr@zayan.example", b.request_id: "info@zayan.example"}, got)
        # 4. disabling the HR mailbox: HR is blocked, never silently the master
        await ms.set_enabled(db, T, hr, False)
        c = await dep.queue_department_email(tenant_id=T, module="hr", template_key="onboarding_invite", to="p@example.org", params={}, link_url="https://a/3", event="inv", source_type="t", source_id=3, actor_system="x", event_unique=dep.unique())
        check("4 a disabled departmental mailbox blocks (no silent fallback to the master)", c.state == "blocked" and "disabled" in (c.message or "") and "administrator" in (c.message or ""), c)
        # 5. the same business event twice without event_unique is not queued twice
        k = dict(tenant_id=T, module="onboarding", template_key="dl_capture_link", to="p@example.org", params={}, link_url="https://a/9", event="once", source_type="t", source_id=77, actor_system="x")
        d1 = await dep.queue_department_email(**k); d2 = await dep.queue_department_email(**k)
        check("5 the same event is queued once", d1.request_id == d2.request_id)
        # 6. unknown module refused
        try:
            await dep.queue_department_email(**{**k, "module": "bogus"}); check("6 unknown module refused", False)
        except ValueError:
            check("6 unknown module refused", True)
    sink.close() if hasattr(sink, "close") else None
    p = sum(1 for r in R if r[0] == "PASS"); f = sum(1 for r in R if r[0] == "FAIL")
    print(f"SUMMARY PASS={p} FAIL={f}")

try:
    asyncio.run(main())
except Exception:
    traceback.print_exc(); print("SUMMARY ERROR")
