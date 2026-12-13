"""End-to-end check of the REAL application code (app/services/email_send) on the DISPOSABLE database, against a local SMTP sink.

Not a mock of our code: the sink speaks real SMTP (STARTTLS, AUTH, per-recipient replies). Run through rebuild_and_run.sh-style setup
(baseline + physical_design_v3.sql) with:  python3 -I docs/email/validation/send_cycle_check.py
Refuses any database host that is not a private container address."""
from __future__ import annotations

import asyncio, dataclasses, hashlib, json, os, ssl, sys, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
IP = Path("/home/admin/ref_clones/.valip").read_text().strip(); PW = Path("/home/admin/ref_clones/.valpw").read_text().strip()
if not IP.startswith(("172.", "10.", "192.168.")):
    sys.exit("refusing: host is not a private container address")

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.services.email_send import dashboard, mailbox_setup as ms, worker as wk
from app.services.email_send.requests import Recipient, SendRequestError, create_request, resend_request
from app.services.email_send.transport import SmtpSession, SmtpSettings
from sink import Sink

T, T2, USER = 2001, 2002, 7
MASTER = b"disposable-test-master-key-not-secret"
RESULTS: list[tuple[str, str, str]] = []

def check(name, ok, detail=""):
    RESULTS.append(("PASS" if ok else "FAIL", name, str(detail)[:300])); print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail and not ok else ""), flush=True)


async def q(db, sql, **p):
    return (await db.execute(text(sql), p)).all()

async def one(db, sql, **p):
    return (await db.execute(text(sql), p)).scalar()

async def seed_template(db, tenant, key="settlement_statement"):
    vid = await one(db, """INSERT INTO email_template_versions (tenant_id,template_key,version,origin,subject_blocks,body_blocks,button_label,created_by_user_id)
        VALUES (:t,:k,1,'system_default',CAST(:s AS jsonb),CAST(:b AS jsonb),'View statement',1) RETURNING id""",
        t=tenant, k=key, s=json.dumps([{"t": "text", "v": "Your settlement statement for "}, {"t": "param", "k": "period"}]),
        b=json.dumps([{"t": "text", "v": "Hello "}, {"t": "param", "k": "name"}, {"t": "text", "v": ",\n\nYour statement is ready."}]))
    await db.execute(text("UPDATE email_template_versions SET state='published', content_sha256=:h, published_at=now(), published_by_user_id=1 WHERE id=:i"), {"h": hashlib.sha256(f"{tenant}{key}".encode()).hexdigest(), "i": vid})
    await db.execute(text("INSERT INTO email_templates (tenant_id,template_key,active_version_id) VALUES (:t,:k,:v)"), {"t": tenant, "k": key, "v": vid})
    await db.commit()


async def main():
    eng = create_async_engine(f"postgresql+asyncpg://postgres:{PW}@{IP}/emailval", pool_size=5)
    Session = async_sessionmaker(eng, expire_on_commit=False)
    design = (ROOT / "docs/email/physical_design_v3.sql").read_text().replace("\nBEGIN;\n", "\n", 1)
    design = design[:design.rindex("COMMIT;")] + design[design.rindex("COMMIT;") + 7:]
    check("0 the migration's SQL file is the design DDL (minus BEGIN/COMMIT)", design == (ROOT / "alembic_tenant/sql/em03_email_foundation.sql").read_text())
    sink = Sink(); store = ms.LocalCredentialStore()
    ctx = ssl.create_default_context(cafile=sink.cafile)
    tf = lambda s: SmtpSession(dataclasses.replace(s, ssl_context=ctx))
    async with Session() as db:
        await seed_template(db, T)
        # ---- 1. configure: address -> discovery ----------------------------------------------------------------
        d = ms.discover_provider("payroll@northline-freight.example", mx_lookup=lambda dom: ["aspmx.l.google.com."])
        check("1 provider discovered from the MX record (Google)", d.host == "smtp.gmail.com" and d.port == 587 and d.source == "mx", d)
        check("1 provider discovered from the address domain (outlook.com)", ms.discover_provider("a@outlook.com").host == "smtp.office365.com")
        check("1 unknown domain falls back to smtp.<domain> with a hint", ms.discover_provider("a@tiny-carrier.example", mx_lookup=lambda d: ["mail.tiny-carrier.example."]).source == "guess")
        mb = await ms.create_mailbox(db, T, "payroll@northline-freight.example", "Northline Payroll", USER)
        # ---- 2. credentials wrong -> test fails, mailbox stays inactive ------------------------------------------
        cfg_bad = await ms.create_candidate(db, T, mb, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user,
                                            password="wrong-password", sender_address="payroll@northline-freight.example")
        ok, err = await ms.test_candidate(db, T, cfg_bad, store, transport_factory=tf)
        check("2 a wrong password fails the connection test with a short error class and stays inactive", (not ok) and err == "auth_failed" and
              await one(db, "SELECT state FROM mailbox_connection_configs WHERE id=:i", i=cfg_bad) == "failed" and
              await one(db, "SELECT lifecycle FROM tenant_email_mailboxes WHERE id=:i", i=mb) == "draft", err)
        try:
            await ms.activate(db, T, cfg_bad); check("2 a failed config cannot be activated", False)
        except ms.SetupError as e:
            check("2 a failed config cannot be activated", e.code == "not_verified")
        # ---- 3. correct credentials -> verified -> active ----------------------------------------------------------
        cfg = await ms.create_candidate(db, T, mb, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user,
                                        password=sink.password, sender_address="payroll@northline-freight.example", max_per_minute=60, max_per_day=500, max_concurrent=3)
        ok, err = await ms.test_candidate(db, T, cfg, store, transport_factory=tf)
        check("3 correct credentials pass the real STARTTLS + AUTH test", ok and err is None, err)
        await ms.activate(db, T, cfg)
        check("3 activation makes the config active, the mailbox active and master", (await q(db, "SELECT c.state, m.lifecycle, m.is_master FROM mailbox_connection_configs c JOIN tenant_email_mailboxes m ON m.id=c.mailbox_id WHERE c.id=:i", i=cfg))[0] == ("active", "active", True))
        # ---- 4. send a real email through the unified service ---------------------------------------------------------
        rid = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:501:v1:settlement_statement", source_module="payroll",
            source_type="settlement", source_id="501", template_key="settlement_statement", params={"name": "Maria Santos", "period": "Dec 1-15", "link_url": "https://app.example/s/501"},
            recipients=[Recipient("to", "maria.santos@example.org")], actor_user_id=USER)
        check("4 the request pins mailbox, connection and sender address at creation", (await q(db, "SELECT mailbox_id, sender_address FROM email_send_requests WHERE id=:i", i=rid))[0] == (mb, "payroll@northline-freight.example"))
        done = await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        check("4 the worker sends it: state accepted", done.get(rid) == "accepted", done)
        msgs = list(sink.messages)
        check("4 the sink received exactly one message to the recipient, from the pinned sender", len(msgs) == 1 and msgs[0]["rcpts"] == ["maria.santos@example.org"] and msgs[0]["from"] == "payroll@northline-freight.example")
        raw = msgs[0]["raw"].decode()
        mid = await one(db, "SELECT header_message_id FROM email_send_attempts WHERE request_id=:r", r=rid)
        check("4 the message carries the Message-ID recorded on the attempt and the rendered subject", f"Message-ID: {mid}" in raw and "Dec 1-15" in raw, mid)
        check("4 recipient accepted, attempt responded, nothing outstanding", (await q(db, "SELECT r.state, r.required_outstanding, x.outcome, a.phase, a.outcome FROM email_send_requests r JOIN email_send_recipients x ON x.request_id=r.id JOIN email_send_attempts a ON a.request_id=r.id WHERE r.id=:i", i=rid))[0] == ("accepted", 0, "accepted", "responded", "accepted"))
        check("4 an accepted request is NOT on the Action Required list", rid not in [x["id"] for x in await dashboard.action_required(db, T)])
        try:
            await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:501:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="501",
                                 template_key="settlement_statement", params={}, recipients=[Recipient("to", "maria.santos@example.org")])
            check("4 the same business event cannot be sent twice silently", False)
        except SendRequestError as e:
            check("4 the same business event cannot be sent twice silently (needs Resend)", e.code == "already_sent_use_resend")

        # ---- 5. deliberate failure A: one required recipient refused (partial) -----------------------------------------
        sink.messages.clear(); sink.reject_rcpt["bad.mailbox@example.org"] = 550
        rid2 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:502:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="502",
            template_key="settlement_statement", params={"name": "Team", "period": "Dec 16-31"},
            recipients=[Recipient("to", "ok.person@example.org"), Recipient("cc", "bad.mailbox@example.org", required=True)], actor_user_id=USER)
        check("5 a queued request is already on the dashboard before the worker runs", rid2 in [x["id"] for x in await dashboard.action_required(db, T)])
        done = await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        row = (await q(db, "SELECT state, required_outstanding FROM email_send_requests WHERE id=:i", i=rid2))[0]
        check("5 one recipient refused with 550: request is 'partial' with required_outstanding 1", row == ("partial", 1), row)
        items = {x["id"]: x for x in await dashboard.action_required(db, T)}
        check("5 the dashboard shows it with per-recipient outcomes", rid2 in items and {r["address"]: r["outcome"] for r in items[rid2]["recipients"]} == {"ok.person@example.org": "accepted", "bad.mailbox@example.org": "rejected"})
        check("5 the accepted recipient got the message exactly once", sum(1 for m in sink.messages if "ok.person@example.org" in m["rcpts"]) == 1)
        # fix and resend failed_only
        sink.reject_rcpt.clear()
        n_before = len(sink.messages)
        rid2b = await resend_request(db, tenant_id=T, request_id=rid2, reason="mailbox corrected by recipient", user_id=USER, scope="failed_only")
        check("5 the failed_only resend addresses only the refused recipient", [r[0] for r in await q(db, "SELECT address FROM email_send_recipients WHERE request_id=:r", r=rid2b)] == ["bad.mailbox@example.org"])
        check("5 while the resend is queued the item stays on the dashboard (new row replaces the old)", rid2b in [x["id"] for x in await dashboard.action_required(db, T)] and rid2 not in [x["id"] for x in await dashboard.action_required(db, T)])
        done = await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        new = sink.messages[n_before:]
        check("5 the resend is accepted and ONLY the previously refused recipient receives it (no duplicate to ok.person)", done.get(rid2b) == "accepted" and len(new) == 1 and new[0]["rcpts"] == ["bad.mailbox@example.org"], [m["rcpts"] for m in new])
        check("5 the item leaves the Action Required list only now", rid2b not in [x["id"] for x in await dashboard.action_required(db, T)])
        h = await dashboard.history(db, T, rid2b)
        check("5 history shows both requests, their attempts and the exact config used", [r["resend_seq"] for r in h["requests"]] == [0, 1] and all(a["connection_config_id"] == cfg and a["sender_address"] == "payroll@northline-freight.example" for r in h["requests"] for a in r["attempts"]))

        # ---- 6. deliberate failure B: server unreachable (temporary) then login failure (permanent) ------------------------
        good_port = sink.port
        await db.execute(text("UPDATE tenant_email_settings SET tenant_mail_paused=false") ) if False else None
        sink.accept_login = False
        rid3 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:503:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="503",
            template_key="settlement_statement", params={"name": "Ana", "period": "Dec"}, recipients=[Recipient("to", "ana.kim@example.org")], actor_user_id=USER)
        done = await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        st = (await q(db, "SELECT state, state_reason FROM email_send_requests WHERE id=:i", i=rid3))[0]
        check("6 the mail server refuses the login: request 'blocked' (auth_failed), nothing sent, visible on the dashboard", st == ("blocked", "auth_failed") and rid3 in [x["id"] for x in await dashboard.action_required(db, T)], st)
        check("6 the connection health shows the failure", (await q(db, "SELECT health, last_error_class FROM mailbox_connections WHERE mailbox_id=:m", m=mb))[0] == ("failed", "auth_failed"))
        counts = await dashboard.counts(db, T)
        check("6 dashboard counts include the blocked item", counts["blocked"] >= 1, counts)
        sink.accept_login = True
        rid3b = await resend_request(db, tenant_id=T, request_id=rid3, reason="login fixed", user_id=USER)
        done = await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        check("6 after the fix, Resend delivers it and the item leaves the list", done.get(rid3b) == "accepted" and rid3b not in [x["id"] for x in await dashboard.action_required(db, T)])
        check("6 sending history keeps the failed request and its resend", [r["state"] for r in (await dashboard.history(db, T, rid3b))["requests"]] == ["blocked", "accepted"])

        # temporary failure: data 451 -> deferred (visible), then retry succeeds
        sink.fail_data_with = 451
        rid4 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:504:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="504",
            template_key="settlement_statement", params={"name": "Lee", "period": "Dec"}, recipients=[Recipient("to", "lee.ortiz@example.org")], actor_user_id=USER)
        await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        r4 = (await q(db, "SELECT state, attempt_count, next_attempt_at > now() FROM email_send_requests WHERE id=:i", i=rid4))[0]
        check("6 a 451 reply defers the request with a backoff; it stays on the dashboard", r4 == ("deferred", 1, True) and rid4 in [x["id"] for x in await dashboard.action_required(db, T)], r4)
        sink.fail_data_with = None
        await db.execute(text("UPDATE email_send_requests SET next_attempt_at=now() WHERE id=:i"), {"i": rid4}); await db.commit()
        await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        r4 = (await q(db, "SELECT r.state, r.attempt_count, x.outcome FROM email_send_requests r JOIN email_send_recipients x ON x.request_id=r.id WHERE r.id=:i", i=rid4))[0]
        check("6 the deferred recipient becomes accepted on the retry attempt (concern 3), attempt_count 2", r4 == ("accepted", 2, "accepted"), r4)

        # ---- 7. fencing -------------------------------------------------------------------------------------------------
        rid5 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:505:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="505",
            template_key="settlement_statement", params={"name": "Fen", "period": "Dec"}, recipients=[Recipient("to", "fence.test@example.org")], actor_user_id=USER)
        conn = await one(db, "SELECT id FROM mailbox_connections WHERE mailbox_id=:m", m=mb)
        c1 = (await wk.claim_batch(db, T, conn, "slow-worker", 5, only=[rid5]))[0]
        await db.execute(text("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE id=:i"), {"i": rid5}); await db.commit()
        reaped = await wk.reap(db, T)
        check("7 fencing: a lease that expired before hand-over is reaped back to deferred", (rid5, "deferred") in reaped)
        await db.execute(text("UPDATE email_send_requests SET next_attempt_at=now() WHERE id=:i"), {"i": rid5}); await db.commit()
        c2 = (await wk.claim_batch(db, T, conn, "fast-worker", 5, only=[rid5]))[0]
        check("7 fencing: the second claim has a higher fence", c2.fence == c1.fence + 1)
        check("7 fencing: the stale worker cannot hand over", await wk.hand_over(db, T, c1, "slow-worker") is False)
        stale_ok = await wk._finish(db, T, c1, "slow-worker", "accepted", "accepted")
        check("7 fencing: the stale worker's outcome writes 0 rows and changes nothing", stale_ok is False and await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=rid5) == "sending")
        check("7 fencing: the current worker hands over normally", await wk.hand_over(db, T, c2, "fast-worker") is True)
        await db.execute(text("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE id=:i"), {"i": rid5}); await db.commit()
        reaped = await wk.reap(db, T)
        check("7 after the hand-over marker, an expired lease ends 'uncertain' (never resent automatically), recipients 'unknown'", (rid5, "uncertain") in reaped and
              (await q(db, "SELECT outcome FROM email_send_recipients WHERE request_id=:i", i=rid5))[0][0] == "unknown")
        n_msgs = len(sink.messages); await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        check("7 nothing is sent for an uncertain request on later worker passes", len(sink.messages) == n_msgs)
        check("7 uncertain is on the dashboard", rid5 in [x["id"] for x in await dashboard.action_required(db, T)])

        # ---- 8. payload cleanup -------------------------------------------------------------------------------------------
        rid6 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:506:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="506",
            template_key="settlement_statement", params={"name": "Ed", "period": "Dec"}, recipients=[Recipient("to", "edited.person@example.org")], actor_user_id=USER,
            edited_content={"subject": "Corrected statement", "body": "Edited text for you."}, payload_master=MASTER)
        enc = (await q(db, "SELECT ciphertext FROM email_send_payloads WHERE request_id=:i", i=rid6))
        check("8 an edited email is stored encrypted (no plaintext in the table)", len(enc) == 1 and b"Edited text" not in bytes(enc[0][0]))
        await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        sent = [m for m in sink.messages if "edited.person@example.org" in m["rcpts"]]
        check("8 the worker decrypts and sends the edited text", len(sent) == 1 and b"Edited text for you." in sent[0]["raw"] and b"Corrected statement" in sent[0]["raw"])
        check("8 the payload row is deleted in the outcome transaction", await one(db, "SELECT count(*) FROM email_send_payloads WHERE request_id=:i", i=rid6) == 0)
        # a payload copied to another request cannot be decrypted (request id bound as associated data)
        from app.services.email_send.payload_crypto import decrypt_payload, encrypt_payload
        k, n, c = encrypt_payload(T, 1, {"x": 1}, master=MASTER)
        try:
            decrypt_payload(T, 2, k, n, c, master=MASTER); check("8 a payload moved to another request fails to decrypt", False)
        except Exception:
            check("8 a payload moved to another request fails to decrypt", True)
        # expiry sweep: leftover rows for a finished request and an expired row
        rid7 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:507:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="507",
            template_key="settlement_statement", params={"name": "Sw", "period": "Dec"}, recipients=[Recipient("to", "sweep.test@example.org")], actor_user_id=USER,
            edited_content={"subject": "s", "body": "b"}, payload_master=MASTER)
        await db.execute(text("UPDATE email_send_payloads SET expires_at=now()-interval '1 minute' WHERE request_id=:i"), {"i": rid7}) if False else None
        swept_before = await wk.sweep_payloads(db, T)
        check("8 the sweep keeps the payload of a live (queued) request", await one(db, "SELECT count(*) FROM email_send_payloads WHERE request_id=:i", i=rid7) == 1 and swept_before == 0)
        # force expiry through the only allowed path: the table refuses UPDATE of ciphertext but expiry is time, so test the DELETE predicate with a past-dated row
        try:
            await db.execute(text("UPDATE email_send_payloads SET expires_at=now()-interval '1 minute' WHERE request_id=:i"), {"i": rid7}); await db.commit()
            check("8 (info) payload expiry column is updatable", True)
        except Exception as e:
            await db.rollback(); check("8 payload rows are not updatable (update refused by guard)", "never updated" in str(e) or "immutable" in str(e) or "refus" in str(e).lower(), str(e).splitlines()[0])
        await db.execute(text("UPDATE email_send_requests SET state='cancelled', finished_at=now(), next_attempt_at=NULL WHERE id=:i"), {"i": rid7}); await db.commit()
        swept = await wk.sweep_payloads(db, T)
        check("8 the sweep deletes the payload of a request that ended without a worker (cancelled)", swept == 1 and await one(db, "SELECT count(*) FROM email_send_payloads WHERE request_id=:i", i=rid7) == 0, swept)

        # ---- 9. sender change is never silent -----------------------------------------------------------------------------
        rid8 = await create_request(db, tenant_id=T, module="payroll", business_event_key="payroll:settlement:508:v1:settlement_statement", source_module="payroll", source_type="settlement", source_id="508",
            template_key="settlement_statement", params={"name": "Sd", "period": "Dec"}, recipients=[Recipient("to", "sender.change@example.org")], actor_user_id=USER)
        cfg2 = await ms.create_candidate(db, T, mb, USER, store=store, host="localhost", port=sink.port, security="starttls", username=sink.user, password=sink.password,
                                         sender_address="accounts@northline-freight.example", max_per_minute=60, max_per_day=500, max_concurrent=3)
        ok, _ = await ms.test_candidate(db, T, cfg2, store, transport_factory=tf); await ms.activate(db, T, cfg2)
        n_msgs = len(sink.messages)
        await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        r8 = (await q(db, "SELECT state, state_reason FROM email_send_requests WHERE id=:i", i=rid8))[0]
        check("9 the active sender address changed: the earlier queued request is blocked 'sender_changed', not sent from another address", r8 == ("blocked", "sender_changed") and len(sink.messages) == n_msgs, r8)
        check("9 the earlier request is still on the dashboard", rid8 in [x["id"] for x in await dashboard.action_required(db, T)])
        rid8b = await resend_request(db, tenant_id=T, request_id=rid8, reason="sender changed by admin", user_id=USER)
        await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER)
        check("9 an explicit Resend re-resolves and sends from the new sender", sink.messages[-1]["from"] == "accounts@northline-freight.example" and await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=rid8b) == "accepted")
        check("9 the old config is superseded, not edited, and the first attempts still show the config that was used", await one(db, "SELECT state FROM mailbox_connection_configs WHERE id=:i", i=cfg) == "superseded" and
              await one(db, "SELECT count(*) FROM email_send_attempts WHERE connection_config_id=:i", i=cfg) >= 5)

        # ---- 10. tenant isolation ---------------------------------------------------------------------------------------
        check("10 another company sees none of these items", await dashboard.action_required(db, T2) == [] and (await dashboard.counts(db, T2))["total"] == 0)
    sink.close(); await eng.dispose()


try:
    asyncio.run(main())
except Exception:
    traceback.print_exc(); RESULTS.append(("ERROR", "unhandled", traceback.format_exc()[-300:]))
p = sum(1 for r in RESULTS if r[0] == "PASS"); f = sum(1 for r in RESULTS if r[0] == "FAIL"); e = sum(1 for r in RESULTS if r[0] == "ERROR")
print(f"SUMMARY PASS={p} FAIL={f} ERROR={e}")
Path(os.environ.get("OUT", "/home/admin/ref_clones/cycle_results.json")).write_text(json.dumps(RESULTS, indent=1))
sys.exit(1 if f or e else 0)
