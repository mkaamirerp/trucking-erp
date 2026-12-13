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

async def one(db, sql, **p):
    return (await db.execute(text(sql), p)).scalar()


async def main():
    eng = create_async_engine(f"postgresql+asyncpg://postgres:{PW}@{IP}/emailval", pool_size=5)
    S = async_sessionmaker(eng, expire_on_commit=False)

    async def opener(tenant_id):                       # stands in for the platform lookup of the tenant database
        async with S() as s:
            yield s
    dep.open_tenant_session_by_id = opener
    sink = Sink(); sink.any_user = True; store = ms.LocalCredentialStore(); ctx = ssl.create_default_context(cafile=sink.cafile)
    tf = lambda s: SmtpSession(dataclasses.replace(s, ssl_context=ctx))

    async def connect(db, address, *, master=False, depts=(), tenant=T):
        mb = await ms.create_mailbox(db, tenant, address, address, USER)
        cfg = await ms.create_candidate(db, tenant, mb, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user,
                                        password=sink.password, sender_address=address)
        ok, err = await ms.test_candidate(db, tenant, cfg, store, transport_factory=tf)
        assert ok, err
        await ms.activate(db, tenant, cfg, make_master=master)
        return mb

    async with S() as db:
        # 1. nothing connected: the action completes, the email is stored as blocked with a clear notice, and nothing is sent
        q0 = await dep.queue_department_email(tenant_id=T, module="hr", template_key="onboarding_invite", to="x@example.org", params={}, link_url="https://a/b",
                                              event="onboarding_invite", source_type="person_application", source_id=1, actor_system="t")
        check("1 no company email connected: blocked, with a plain reason, not 'sent'", q0.state == "blocked" and not q0.accepted_for_sending and "not set up for HR" in (q0.message or "") and "Everything else was saved" in (q0.message or ""), q0)
        # 2. master connected: every department falls to the master
        master = await connect(db, "office@zayan.example", master=True)
        jobs = [
            ("hr", "employment_offer", "daniel@example.org", {"company": "Zayan Logistics", "employee_name": "Daniel Fraser", "expires": "January 5, 2027"}, "https://a/offer?token=T1", "Your offer from Zayan Logistics", "Daniel Fraser"),
            ("hr", "compensation_rate_notice", "daniel@example.org", {"first_name": "Daniel", "previous_rate": "$0.68 per mile", "new_rate": "$0.70 per mile", "effective_date": "April 26, 2027"}, None, "Your compensation rate has been updated", "$0.70 per mile"),
            ("hr", "onboarding_invite", "maria@example.org", {}, "https://a/onboarding?token=T2", "Your onboarding link", "Start onboarding"),
            ("hr", "dl_capture_link", "maria@example.org", {}, "https://a/capture?token=T3", "Photograph your driver licence", "Photograph licence"),
            ("hr", "onboarding_document_request", "maria@example.org", {"subject": "Documents needed for your application", "body": "Please upload your void cheque."}, None, "Documents needed for your application", "void cheque"),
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
            check(f"2 {tpl}: right subject and content, sent from the master address (office@, not info@)" , m is not None and "office@zayan.example" in m["from"] and m["mid"].endswith("@zayan.example>"), tpl)
            if link and m is not None:
                check(f"2 {tpl}: carries its link", link in m["text"])
        # --- helper: queue one invite-style mail for a department and report (state, sender, route_source)
        async def go(mod, tenant=T, n=[0]):
            n[0] += 1
            q = await dep.queue_department_email(tenant_id=tenant, module=mod, template_key="onboarding_invite", to="p@example.org", params={}, link_url=f"https://a/{n[0]}",
                                                 event="inv", source_type="t", source_id=n[0], actor_system="x", event_unique=dep.unique())
            row = (await db.execute(text("SELECT state, sender_address, route_source, state_reason FROM email_send_requests WHERE id=:i"), {"i": q.request_id})).first()
            return q, tuple(row)
        from app.services.email_send import accounts as acc
        def save(**kw):
            base = dict(password=sink.password, host="localhost", port=sink.port, security="starttls", departments=[], is_master=False, mailbox_id=None, transport_factory=tf)
            base.update(kw); return acc.save_account(db, T, USER, store, **base)
        # 3. the page's Create: HR + Onboarding on ONE account (real login + real test message to the account itself)
        n0 = len(sink.messages)
        r = await save(email="hr@zayan.example", departments=["hr", "onboarding"])
        hr = r["mailbox_id"]
        check("3 Create sends a real test message to the account itself and activates it", r["ok"] and len(sink.messages) == n0 + 1 and sink.messages[-1]["rcpts"] == ["hr@zayan.example"], r)
        _, (st, snd, rs, _r) = await go("hr"); _, (st2, snd2, rs2, _r2) = await go("onboarding"); _, (st3, snd3, rs3, _r3) = await go("dispatch")
        check("3 one account serves two departments; an unassigned department uses the master", (snd, snd2, snd3) == ("hr@zayan.example", "hr@zayan.example", "office@zayan.example") and (rs, rs3) == ("override", "master"), (snd, snd2, snd3))
        # 4. move Onboarding to a second account: it leaves the first (a department belongs to one account at most)
        r2 = await save(email="careers@zayan.example", departments=["onboarding"])
        ov = await es.overview(db, T); by = {m["email_address"]: m["departments"] for m in ov["mailboxes"]}
        check("4 moving Onboarding to a second account takes it from the first and reports the move", r2["moved"] == ["onboarding"] and by["hr@zayan.example"] == ["hr"] and by["careers@zayan.example"] == ["onboarding"], (r2, by))
        # 5. a failed test creates nothing and never replaces a working configuration
        sink.accept_login = False
        bad = await save(email="payroll@zayan.example", departments=["payroll"], password="wrong")
        nrows = await db.scalar(text("SELECT count(*) FROM tenant_email_mailboxes WHERE tenant_id=:t AND lifecycle IN ('active','suspended') AND email_address='payroll@zayan.example'"), {"t": T})
        edit_bad = await save(mailbox_id=hr, email="hr@zayan.example", departments=["hr"], password="wrong")
        sink.accept_login = True
        _, (st, snd, _a, _b) = await go("hr")
        check("5 a failed test (new account or edit) is reported, lists nothing, and the working account keeps sending", (not bad["ok"]) and bad["error_class"] == "auth_failed" and nrows == 0 and (not edit_bad["ok"]) and snd == "hr@zayan.example" and st == "queued", (bad, edit_bad, st, snd))
        # 6. Edit with the password left empty keeps the stored one (and still tests the account); departments change
        n1 = len(sink.messages)
        r3 = await save(mailbox_id=hr, email="hr@zayan.example", departments=["hr", "payroll"], password="")
        _, (st, snd, _a, _b) = await go("payroll")
        check("6 Edit with an empty password keeps the stored password, retests with a real message, and changes departments", r3["ok"] and len(sink.messages) == n1 + 1 and snd == "hr@zayan.example", (r3, snd))
        # 7. disabled department account: that department sends from the MASTER while it is disabled
        await ms.set_enabled(db, T, hr, False)
        res = {m: (await go(m))[1] for m in ("hr", "payroll", "onboarding")}
        check("7 a DISABLED department account: its departments send from the master email while it is disabled", res["hr"][:3] == ("queued", "office@zayan.example", "master") and res["payroll"][1] == "office@zayan.example" and res["onboarding"][1] == "careers@zayan.example", res)
        await ms.set_enabled(db, T, hr, True)
        # 8. FAILED account (last test failed): that department's mail is ON HOLD and never switches to the master
        await db.execute(text("UPDATE mailbox_connections SET health='failed', last_error_class='auth_failed' WHERE tenant_id=:t AND mailbox_id=:m"), {"t": T, "m": hr}); await db.commit()
        q8, row8 = await go("hr"); _, row8b = await go("dispatch")
        check("8 a FAILED account holds its department's mail (blocked, not the master); other departments are unaffected", row8[0] == "blocked" and row8[3] == "account_on_hold" and row8b[1] == "office@zayan.example" and "on hold" in (q8.message or ""), (row8, q8.message))
        ok_t, _e = await ms.retest_active(db, T, hr, store, send_to="hr@zayan.example", transport_factory=tf)
        _, row8c = await go("hr")
        check("8 the Test button clears the hold", ok_t and row8c[0] == "queued" and row8c[1] == "hr@zayan.example", row8c)
        # 9. master disabled / failed / deleted: departments without an account (and disabled accounts' departments) cannot send; the user gets the notice
        await ms.set_enabled(db, T, master, False)
        q9, row9 = await go("management"); await ms.set_enabled(db, T, hr, False); q9b, row9b = await go("hr")
        check("9 master disabled: unassigned departments (and departments of a disabled account) are blocked with the 'not set up' notice, the action itself is not stopped",
              row9[0] == "blocked" and row9b[0] == "blocked" and "not set up for Management" in (q9.message or "") and "Everything else was saved" in (q9.message or ""), (row9, row9b, q9.message))
        await ms.set_enabled(db, T, hr, True); await ms.set_enabled(db, T, master, True)
        await db.execute(text("UPDATE mailbox_connections SET health='failed' WHERE tenant_id=:t AND mailbox_id=:m"), {"t": T, "m": master}); await db.commit()
        _, row9c = await go("management")
        check("9 master test failed: its mail is on hold", row9c[0] == "blocked" and row9c[3] == "account_on_hold", row9c)
        await db.execute(text("UPDATE mailbox_connections SET health='ok' WHERE tenant_id=:t AND mailbox_id=:m"), {"t": T, "m": master}); await db.commit()
        # 10. onboarding is selectable again (kept in the list); unknown departments are refused; module order is the page's
        check("10 the department list is the page's, in order, with Onboarding kept", [c for c, _ in es.MODULES] == ["hr", "payroll", "dispatch", "accounting", "onboarding", "management", "general"])
        try:
            await save(email="x@zayan.example", departments=["bogus"]); check("10 an unknown department is refused", False)
        except ValueError:
            check("10 an unknown department is refused", True)
        async def drain():
            for _ in range(8):
                await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        await drain()
        # 11. delete: a department account's departments return to the master; the master itself can be deleted
        deps = await ms.remove_mailbox(db, T, hr, confirm=False)
        check("11 delete asks first (nothing changes) and then archives; departments use the master again", deps == ["hr", "payroll"] and await one(db, "SELECT lifecycle FROM tenant_email_mailboxes WHERE id=:i", i=hr) == "active")
        await ms.remove_mailbox(db, T, hr, confirm=True)
        _, row11 = await go("hr")
        check("11 after delete, HR sends from the master", row11[1] == "office@zayan.example" and await one(db, "SELECT lifecycle FROM tenant_email_mailboxes WHERE id=:i", i=hr) == "archived", row11)
        await drain()
        await ms.remove_mailbox(db, T, master, confirm=True)
        q11, row11b = await go("dispatch"); _, row11c = await go("onboarding")
        check("11 master deleted: unassigned departments are blocked; departments with their own account still send", row11b[0] == "blocked" and row11c[1] == "careers@zayan.example", (row11b, row11c))
        rm = await save(email="newmaster@zayan.example", is_master=True)
        _, row11d = await go("dispatch")
        check("11 a new master can be connected after deleting the old one", rm["ok"] and row11d[1] == "newmaster@zayan.example", row11d)
        # 12. tenant isolation
        other = await save(email="dispatch@northline.example", is_master=True) if False else None
        mbo = await ms.create_mailbox(db, 3009, "dispatch@northline.example", "x", USER)
        cfgo = await ms.create_candidate(db, 3009, mbo, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user, password=sink.password, sender_address="dispatch@northline.example")
        okc, _e = await ms.test_candidate(db, 3009, cfgo, store, transport_factory=tf); await ms.activate(db, 3009, cfgo, make_master=True)
        _, row12 = await go("hr", tenant=3009); _, row12b = await go("hr", tenant=T_EMPTY)
        check("12 tenant isolation: company B sends only from its own master; company C (nothing configured) is blocked", row12[1] == "dispatch@northline.example" and row12b[0] == "blocked", (row12, row12b))
        # 13. the sender cannot depend on the user or role
        import inspect
        check("13 no user or role parameter can influence the sender", not any(k in inspect.signature(dep.queue_department_email).parameters for k in ("user", "role", "actor_role", "mailbox_id")))
    sink.close() if hasattr(sink, "close") else None
    p = sum(1 for r in R if r[0] == "PASS"); f = sum(1 for r in R if r[0] == "FAIL")
    print(f"SUMMARY PASS={p} FAIL={f}")

try:
    asyncio.run(main())
except Exception:
    traceback.print_exc(); print("SUMMARY ERROR")
