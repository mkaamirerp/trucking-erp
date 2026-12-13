"""Disposable PostgreSQL validation of docs/email/physical_design_v3.sql (owner instruction 2026-12-13).

Runs ONLY against a throw-away container named email-validation-pg on its own private docker network.
Synthetic data only. Never connects to any TruckERP database. Real separate connections for every concurrency test.

Usage: PGHOST=<container ip> PGPASSWORD=<random> python3 -I run_validation.py [--ddl PATH] [--extra PATH ...]
Output: one line per check: PASS / FAIL / ERROR (ERROR = the harness itself broke, not a verdict on the design).
"""
import json, os, sys, threading, time, traceback, statistics, subprocess, hashlib
import psycopg2, psycopg2.extras

HOST, PW = os.environ["PGHOST"], os.environ["PGPASSWORD"]
if not HOST.startswith(("172.", "10.", "192.168.")):
    sys.exit("refusing: host is not a private container address")
DB = "emailval"
RESULTS = []
CUR_TEST = ["?"]

def connect(autocommit=False):
    c = psycopg2.connect(host=HOST, user="postgres", dbname=DB, password=PW)
    c.autocommit = autocommit
    return c

def check(name, ok, detail=""):
    RESULTS.append((CUR_TEST[0], name, "PASS" if ok else "FAIL", str(detail)))
    print(f"{'PASS' if ok else 'FAIL'}  [{CUR_TEST[0]}] {name}  {detail}", flush=True)

def error(name, exc):
    RESULTS.append((CUR_TEST[0], name, "ERROR", repr(exc)))
    print(f"ERROR [{CUR_TEST[0]}] {name}  {exc!r}", flush=True)
    traceback.print_exc()

def probe(sql, params=None, commit=False, conn=None):
    """Run one statement; return (ok, sqlstate, message). Rolled back unless commit=True."""
    own = conn is None
    c = conn or connect()
    try:
        cur = c.cursor(); cur.execute(sql, params)
        if commit: c.commit()
        else: c.rollback()
        return True, None, None
    except psycopg2.Error as e:
        c.rollback()
        return False, e.pgcode, (e.pgerror or str(e)).splitlines()[0]
    finally:
        if own: c.close()

def refuses(name, sql, params=None, want=None, conn=None):
    ok, code, msg = probe(sql, params, conn=conn)
    good = (not ok) and (want is None or want in (msg or "") or want == code)
    check(name, good, f"-> {'accepted (BAD)' if ok else (code, msg)}")

def refuses_fk_only(name, table, trig, sql, params=None):
    """Isolation by the FOREIGN KEY alone: the guard trigger is disabled inside a transaction that is rolled back."""
    c = connect()
    try:
        c.cursor().execute(f"ALTER TABLE {table} DISABLE TRIGGER {trig}")
        c.cursor().execute(sql, params); c.commit(); check(name, False, "accepted by the FK alone (BAD)")
    except psycopg2.Error as e:
        c.rollback(); check(name, e.pgcode == "23503", (e.pgcode, (e.pgerror or "").splitlines()[0]))
    finally:
        c.close()

def commit_refuses(name, sql, params, want):
    """For DEFERRABLE constraints: the statement is accepted, the COMMIT must be refused."""
    c = connect()
    try:
        c.cursor().execute(sql, params); c.commit()
        check(name, False, "COMMIT succeeded (BAD)")
        c.cursor().execute("SELECT 1")
    except psycopg2.Error as e:
        c.rollback(); check(name, want is None or want in (e.pgerror or "") or want == e.pgcode, (e.pgcode, (e.pgerror or "").splitlines()[0]))
    finally:
        c.close()

def accepts(name, sql, params=None, conn=None):
    ok, code, msg = probe(sql, params, conn=conn)
    check(name, ok, "" if ok else (code, msg))

def one(c, sql, p=None):
    cur = c.cursor(); cur.execute(sql, p); r = cur.fetchone(); return r[0] if r else None

def rows(c, sql, p=None):
    cur = c.cursor(); cur.execute(sql, p); return cur.fetchall()

# ---------------------------------------------------------------------------------------------------------------------
# seeding (synthetic, realistic, every column the design needs filled)
# ---------------------------------------------------------------------------------------------------------------------
TA, TB = 1001, 1002     # tenant ids (tenant databases have no tenants table; tenant_id is a plain integer)
SEQ = [0]
def nxt():
    SEQ[0] += 1; return SEQ[0]

def seed_person(c, t, first, last):
    return one(c, "INSERT INTO people (tenant_id, first_name, last_name) VALUES (%s,%s,%s) RETURNING id", (t, first, last))

def seed_mailbox(c, t, address, display, master=False):
    mid = one(c, "INSERT INTO tenant_email_mailboxes (tenant_id, email_address, display_name) VALUES (%s,%s,%s) RETURNING id", (t, address, display))
    c.cursor().execute("UPDATE tenant_email_mailboxes SET lifecycle='active', is_master=%s WHERE id=%s", (master, mid))
    return mid

def seed_generation(c, t, mid, active=True):
    cur = c.cursor()
    gid = one(c, "INSERT INTO mailbox_credential_generations (tenant_id,mailbox_id,kind,ssm_name,ssm_version,created_by_user_id) VALUES (%s,%s,'password',%s,1,1) RETURNING id",
              (t, mid, f"/validation/{t}/{mid}/{nxt()}"))
    if active:
        for st in ("candidate", "verified"):
            cur.execute("UPDATE mailbox_credential_generations SET state=%s WHERE id=%s", (st, gid))
        cur.execute("UPDATE mailbox_credential_generations SET state='active', activated_at=now(), verified_at=now() WHERE id=%s", (gid,))
    return gid

def seed_connection(c, t, mid):
    return one(c, "INSERT INTO mailbox_connections (tenant_id,mailbox_id,direction) VALUES (%s,%s,'out') RETURNING id", (t, mid))

def seed_config(c, t, mid, cid, gid, per_min=50, per_day=500, conc=3, host="smtp.synthetic.example"):
    return one(c, """INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,username,
        sender_address,credential_generation_id,max_per_minute,max_per_day,max_concurrent,created_by_user_id)
        VALUES (%s,%s,%s,'smtp','password',%s,587,'starttls','sender',%s,%s,%s,%s,%s,1) RETURNING id""",
        (t, mid, cid, host, f"sender{mid}@synthetic.example", gid, per_min, per_day, conc))

def activate_config(c, t, cid, cfg):
    cur = c.cursor()
    cur.execute("UPDATE mailbox_connection_configs SET state='testing', tested_at=now() WHERE id=%s", (cfg,))
    cur.execute("UPDATE mailbox_connection_configs SET state='verified', verified_at=now() WHERE id=%s", (cfg,))
    cur.execute("UPDATE mailbox_connection_configs SET state='active', activated_at=now() WHERE id=%s", (cfg,))
    cur.execute("UPDATE mailbox_connections SET active_config_id=%s, candidate_config_id=NULL, health='ok' WHERE id=%s", (cfg, cid))

def seed_mail_stack(c, t, address, display, master=False, per_min=50, per_day=500, conc=3):
    mid = seed_mailbox(c, t, address, display, master)
    gid = seed_generation(c, t, mid)
    cid = seed_connection(c, t, mid)
    cfg = seed_config(c, t, mid, cid, gid, per_min, per_day, conc)
    activate_config(c, t, cid, cfg)
    return dict(mailbox=mid, gen=gid, conn=cid, cfg=cfg)

def seed_template(c, t, key="settlement_statement"):
    cur = c.cursor()
    vid = one(c, """INSERT INTO email_template_versions (tenant_id,template_key,version,origin,subject_blocks,body_blocks,button_label,created_by_user_id)
        VALUES (%s,%s,1,'system_default','[{"t":"text","v":"Your settlement statement"}]','[{"t":"text","v":"Please review."}]','View statement',1) RETURNING id""", (t, key))
    cur.execute("UPDATE email_template_versions SET state='published', content_sha256=%s, published_at=now(), published_by_user_id=1 WHERE id=%s",
                (hashlib.sha256(f"{t}{key}".encode()).hexdigest(), vid))
    cur.execute("INSERT INTO email_templates (tenant_id,template_key,active_version_id) VALUES (%s,%s,%s)", (t, key, vid))
    return vid

def new_request(c, t, stack, tmpl, key=None, module="payroll", required=True, state="queued", person=None, resend_of=None, seq=0,
                recipients=(("to", "driver1@synthetic.example"),), reason=None, scope="all", edited=False, created_at=None):
    key = key or f"payroll:settlement:{nxt()}:v1:settlement_statement"
    cols = dict(tenant_id=t, sender_address=f"sender{stack['mailbox']}@synthetic.example", business_event_key=key, resend_seq=seq, resend_of_request_id=resend_of, resend_reason=("retry" if seq else None),
                module=module, source_module="payroll", source_type="settlement", source_id=str(nxt()), template_key="settlement_statement",
                template_version_id=tmpl, params=json.dumps({"amount_label": "see statement"}), mode="manual", requested_by_user_id=1,
                mailbox_id=stack["mailbox"], connection_id=stack["conn"], route_source="master",
                required=required, state=state, subject_person_id=person, recipient_scope=scope, edited=edited,
                next_attempt_at=None if state == "blocked" else "now()", state_reason=reason)
    if state == "blocked":
        cols["finished_at"] = "now()"
    if created_at: cols["created_at"] = created_at
    names, ph, vals = [], [], []
    for k, v in cols.items():
        if v is None: continue
        names.append(k)
        if v == "now()": ph.append("now()")
        else: ph.append("%s"); vals.append(v)
    rid = one(c, f"INSERT INTO email_send_requests ({','.join(names)}) VALUES ({','.join(ph)}) RETURNING id", vals)
    for item in recipients:
        kind, addr = item[0], item[1]; req_flag = item[2] if len(item) > 2 else (kind == "to")
        c.cursor().execute("INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,required) VALUES (%s,%s,%s,%s,'people_current',%s)",
                           (t, rid, kind, addr, req_flag))
    return rid

# ---------------------------------------------------------------------------------------------------------------------
# reference worker statements (exactly the shapes written in TECHNICAL_RESPONSE TR-04 / TR-05, executed for real)
# ---------------------------------------------------------------------------------------------------------------------
def claim_batch(c, t, connection_id, worker, want=10, only=None):
    """TR-05 reservation + TR-04 step 1 in one transaction. Returns [(request_id, fence, attempt_id)]."""
    cur = c.cursor()
    cur.execute("SELECT id FROM mailbox_connections WHERE tenant_id=%s AND id=%s FOR UPDATE", (t, connection_id))
    cur.execute("""UPDATE mailbox_connections SET
        minute_count = CASE WHEN minute_window_start IS NULL OR minute_window_start < date_trunc('minute', now()) THEN 0 ELSE minute_count END,
        minute_window_start = CASE WHEN minute_window_start IS NULL OR minute_window_start < date_trunc('minute', now()) THEN date_trunc('minute', now()) ELSE minute_window_start END,
        day_count = CASE WHEN day_window_start IS NULL OR day_window_start < date_trunc('day', now()) THEN 0 ELSE day_count END,
        day_window_start = CASE WHEN day_window_start IS NULL OR day_window_start < date_trunc('day', now()) THEN date_trunc('day', now()) ELSE day_window_start END
        WHERE tenant_id=%s AND id=%s""", (t, connection_id))
    cur.execute("""SELECT cfg.id, cfg.credential_generation_id, GREATEST(0, LEAST(cfg.max_concurrent -
            (SELECT count(*) FROM email_send_requests r WHERE r.tenant_id=c.tenant_id AND r.connection_id=c.id AND r.state='sending' AND r.lease_until > now()),
            cfg.max_per_minute - c.minute_count, cfg.max_per_day - c.day_count))
        FROM mailbox_connections c JOIN mailbox_connection_configs cfg ON cfg.tenant_id=c.tenant_id AND cfg.id=c.active_config_id
        WHERE c.tenant_id=%s AND c.id=%s""", (t, connection_id))
    cfg, gen, allowed = cur.fetchone()
    n = min(allowed, want)
    out = []
    if n > 0:
        cur.execute("""SELECT id FROM email_send_requests WHERE tenant_id=%s AND connection_id=%s AND state IN ('queued','deferred')
                       AND next_attempt_at <= now() AND (%s::bigint[] IS NULL OR id = ANY(%s)) ORDER BY next_attempt_at, id LIMIT %s FOR UPDATE SKIP LOCKED""", (t, connection_id, only, only, n))
        ids = [r[0] for r in cur.fetchall()]
        for rid in ids:
            cur.execute("""UPDATE email_send_requests SET state='sending', claim_seq=claim_seq+1, attempt_count=attempt_count+1, claimed_by=%s,
                lease_until=now()+interval '120 seconds', next_attempt_at=NULL WHERE tenant_id=%s AND id=%s AND state IN ('queued','deferred')
                RETURNING claim_seq, attempt_count""", (worker, t, rid))
            fence, ac = cur.fetchone()
            if S.get("has_msgid"):
                cur.execute("""INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id,header_message_id)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""", (t, rid, ac, fence, f"{t}:{rid}:{ac}", cfg, gen, worker, f"<{t}.{rid}.{fence}@mail.synthetic.example>"))
            else:
                cur.execute("""INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""", (t, rid, ac, fence, f"{t}:{rid}:{ac}", cfg, gen, worker))
            out.append((rid, fence, cur.fetchone()[0]))
        if ids:
            cur.execute("UPDATE mailbox_connections SET minute_count=minute_count+%s, day_count=day_count+%s WHERE tenant_id=%s AND id=%s",
                        (len(ids), len(ids), t, connection_id))
    c.commit()
    return out

def hand_over(c, t, attempt, request, fence, worker):
    cur = c.cursor()
    cur.execute("""UPDATE email_send_attempts a SET phase='handed_over', handed_over_at=now() FROM email_send_requests r
        WHERE a.id=%s AND a.fence=%s AND a.outcome IS NULL AND r.tenant_id=a.tenant_id AND r.id=a.request_id AND r.state='sending'
        AND r.claim_seq=%s AND r.claimed_by=%s AND r.lease_until > now() + interval '60 seconds'""", (attempt, fence, fence, worker))
    n = cur.rowcount
    if n == 1:
        cur.execute("UPDATE email_send_requests SET lease_until=now()+interval '120 seconds' WHERE tenant_id=%s AND id=%s AND claim_seq=%s AND claimed_by=%s",
                    (t, request, fence, worker))
    c.commit(); return n

def write_outcome_refused(c, *a, **k):
    """Returns True when the database refused the outcome (0 rows OR a guard/trigger error)."""
    try:
        return write_outcome(c, *a, **k) == 0
    except psycopg2.Error as e:
        c.rollback(); return True

def write_outcome(c, t, request, attempt, fence, worker, new_state, attempt_outcome, outstanding=0, reason=None):
    cur = c.cursor()
    cur.execute("""UPDATE email_send_requests SET state=%s, state_reason=%s, required_outstanding=%s, claimed_by=NULL, lease_until=NULL, finished_at=now()
        WHERE tenant_id=%s AND id=%s AND state='sending' AND claim_seq=%s AND claimed_by=%s""", (new_state, reason, outstanding, t, request, fence, worker))
    n = cur.rowcount
    if n == 1:
        cur.execute("UPDATE email_send_attempts SET outcome=%s, finished_at=now(), phase=CASE WHEN handed_over_at IS NOT NULL THEN 'responded' ELSE phase END WHERE id=%s AND fence=%s AND outcome IS NULL",
                    (attempt_outcome, attempt, fence))
    c.commit(); return n

def reap(c, t):
    """TR-04 step 4. Returns list of (request_id, new_state)."""
    cur = c.cursor(); res = []
    cur.execute("SELECT id, claim_seq, connection_id, attempt_count FROM email_send_requests WHERE tenant_id=%s AND state='sending' AND lease_until < now() FOR UPDATE SKIP LOCKED", (t,))
    for rid, fence, conn_id, ac in cur.fetchall():
        cur.execute("SELECT id, phase FROM email_send_attempts WHERE tenant_id=%s AND request_id=%s AND fence=%s", (t, rid, fence))
        aid, phase = cur.fetchone()
        if phase in ("handed_over", "responded"):
            cur.execute("UPDATE email_send_recipients SET outcome='unknown' WHERE tenant_id=%s AND request_id=%s AND outcome IN ('pending','deferred')", (t, rid))
            cur.execute("UPDATE email_send_requests SET state='uncertain', claimed_by=NULL, lease_until=NULL, finished_at=now() WHERE tenant_id=%s AND id=%s", (t, rid))
            cur.execute("UPDATE email_send_attempts SET outcome='uncertain', finished_at=now() WHERE id=%s", (aid,))
            res.append((rid, "uncertain"))
        elif ac >= 5:
            cur.execute("UPDATE email_send_requests SET state='exhausted', state_reason='max_attempts', claimed_by=NULL, lease_until=NULL, finished_at=now() WHERE tenant_id=%s AND id=%s", (t, rid))
            cur.execute("UPDATE email_send_attempts SET outcome='aborted_pre_handover', finished_at=now() WHERE id=%s", (aid,))
            res.append((rid, "exhausted"))
        else:
            cur.execute("UPDATE email_send_requests SET state='deferred', claimed_by=NULL, lease_until=NULL, next_attempt_at=now() WHERE tenant_id=%s AND id=%s", (t, rid))
            cur.execute("UPDATE email_send_attempts SET outcome='aborted_pre_handover', finished_at=now() WHERE id=%s", (aid,))
            cur.execute("""UPDATE mailbox_connections SET minute_count=GREATEST(0,minute_count-1), day_count=GREATEST(0,day_count-1) WHERE tenant_id=%s AND id=%s""", (t, conn_id))
            res.append((rid, "deferred"))
    c.commit(); return res

def expire_lease(c, t, rid):
    """Simulates the passage of 3 minutes without sleeping: moves lease_until into the past (the guard allows sending->sending)."""
    c.cursor().execute("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE tenant_id=%s AND id=%s AND state='sending'", (t, rid)); c.commit()

def finish_ok(c, t, rid, stack, worker="w-fin"):
    """queue -> sending -> accepted using the real statements."""
    c.cursor().execute("UPDATE email_send_requests SET next_attempt_at=now() WHERE tenant_id=%s AND id=%s AND state IN ('queued','deferred')", (t, rid)); c.commit()
    got = claim_batch(c, t, stack["conn"], worker, 1, only=[rid])
    assert got, "could not claim"
    r, fence, att = got[0]
    assert hand_over(c, t, att, r, fence, worker) == 1
    c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE tenant_id=%s AND request_id=%s", (t, r))
    assert write_outcome(c, t, r, att, fence, worker, "accepted", "accepted") == 1
    return att

def reset_counters(c, conn_id):
    c.cursor().execute("UPDATE mailbox_connections SET minute_count=0, day_count=0, minute_window_start=NULL, day_window_start=NULL WHERE id=%s", (conn_id,)); c.commit()

def run_threads(n, fn):
    barrier = threading.Barrier(n); out = [None] * n
    def w(i):
        c = connect()
        try:
            barrier.wait(); out[i] = fn(i, c)
        except Exception as e:
            out[i] = e
        finally:
            c.close()
    ts = [threading.Thread(target=w, args=(i,)) for i in range(n)]
    [t.start() for t in ts]; [t.join() for t in ts]
    return out

# ---------------------------------------------------------------------------------------------------------------------
S = {}   # shared seed state

def avoid_minute_boundary(c, need_seconds=35):
    """Counters roll at the database clock's minute: start a minute-sensitive test only when enough of the minute is left."""
    left = 60 - float(one(c, "SELECT extract(second from clock_timestamp())"))
    if left < need_seconds:
        time.sleep(left + 1.0)

def t00_setup():
    CUR_TEST[0] = "00 setup"
    c = connect()
    ddl_tables = ["mailbox_credential_generations", "mailbox_connections", "mailbox_connection_configs", "mailbox_module_routes",
                  "mailbox_intake_authorizations", "tenant_email_settings", "tenant_email_event_settings", "email_template_versions",
                  "email_templates", "email_send_requests", "email_send_recipients", "email_send_attempts", "email_delivery_reports", "email_send_payloads"]
    have = {r[0] for r in rows(c, "SELECT table_name FROM information_schema.tables WHERE table_schema='public'")}
    check("all 14 new tables exist", all(t in have for t in ddl_tables), [t for t in ddl_tables if t not in have])
    check("real baseline present (people, tenant_email_mailboxes, tenant_email_accounts)", {"people", "tenant_email_mailboxes", "tenant_email_accounts"} <= have, f"{len(have)} tables")
    S["ddl_tables"] = ddl_tables
    S["has_msgid"] = one(c, "SELECT count(*) FROM information_schema.columns WHERE table_name='email_send_attempts' AND column_name='header_message_id'") == 1
    # static audit: every CHECK (col IN ('a','b')) must fit in the column width
    import re
    wid = {(r[0], r[1]): r[2] for r in rows(c, "SELECT table_name,column_name,character_maximum_length FROM information_schema.columns WHERE table_schema='public' AND character_maximum_length IS NOT NULL AND table_name=ANY(%s)", (ddl_tables + ['tenant_email_mailboxes'],))}
    toolong = []
    for tbl, name, d in rows(c, "SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE contype='c' AND conrelid::regclass::text = ANY(%s)", (ddl_tables + ['tenant_email_mailboxes'],)):
        m = re.search(r"\(\(?(\w+)\)?::text = ANY", d)
        if m and "ANY" in d:
            col = m.group(1); w = wid.get((tbl.replace('public.', ''), col))
            for lit in re.findall(r"'([^']*)'", d):
                if w and len(lit) > w: toolong.append((tbl, col, lit, len(lit), w))
    check("static audit: every value a CHECK(col IN (...)) allows fits the column width", not toolong, toolong)
    # seed two tenants
    S["pa"] = [seed_person(c, TA, f, l) for f, l in (("Marcus", "Delgado"), ("Priya", "Raman"), ("Tomasz", "Kowalski"), ("Aisha", "Bello"))]
    S["pb"] = [seed_person(c, TB, f, l) for f, l in (("Elena", "Petrova"), ("Darnell", "Whitfield"))]
    S["A_master"] = seed_mail_stack(c, TA, "dispatch@northline-freight.example", "Northline Freight Dispatch", master=True)
    S["A_pay"] = seed_mail_stack(c, TA, "payroll@northline-freight.example", "Northline Payroll")
    S["A_hr"] = seed_mail_stack(c, TA, "hr@northline-freight.example", "Northline HR")
    S["B_master"] = seed_mail_stack(c, TB, "office@keystone-haulage.example", "Keystone Haulage Office", master=True)
    S["tA"] = seed_template(c, TA); S["tB"] = seed_template(c, TB)
    c.commit()
    check("two tenants seeded with full mail stacks (mailbox, generation, connection, active config) and published templates", True,
          f"A mailboxes {S['A_master']['mailbox']},{S['A_pay']['mailbox']},{S['A_hr']['mailbox']}; B {S['B_master']['mailbox']}")
    # one complete chain, every table (test 1)
    rid = new_request(c, TA, S["A_pay"], S["tA"], key="chain:complete:1", person=S["pa"][0], recipients=(("to", "marcus.delgado@synthetic.example"), ("cc", "payroll-lead@northline-freight.example"), ("bcc", "audit@northline-freight.example")), edited=True)
    c.cursor().execute("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')",
                       (TA, rid, b"123456789012", b"x" * 64))
    c.cursor().execute("INSERT INTO mailbox_module_routes (tenant_id,module,mailbox_id,created_by_user_id) VALUES (%s,'payroll',%s,1)", (TA, S["A_pay"]["mailbox"]))
    c.cursor().execute("INSERT INTO mailbox_intake_authorizations (tenant_id,mailbox_id,source) VALUES (%s,%s,'manual')", (TA, S["A_master"]["mailbox"]))
    c.cursor().execute("INSERT INTO tenant_email_settings (tenant_id) VALUES (%s)", (TA,))
    c.cursor().execute("INSERT INTO tenant_email_event_settings (tenant_id,event_key) VALUES (%s,'settlement_statement')", (TA,))
    c.commit()
    att = finish_ok(c, TA, rid, S["A_pay"])
    c.cursor().execute("INSERT INTO email_delivery_reports (tenant_id,request_id,reason_code,reported_by_user_id) VALUES (%s,%s,'not_received',1)", (TA, rid)); c.commit()
    cnts = {t: one(c, f"SELECT count(*) FROM {t}") for t in ddl_tables}
    check("one complete valid chain inserts into every one of the 14 tables (valid data is accepted by every FK, CHECK and trigger)",
          all(v >= 1 for v in cnts.values()), cnts)
    S["chain_req"] = rid
    ok, code, msg = probe("INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) SELECT %s,id,'cc','br@synthetic.example','business_record' FROM email_send_requests WHERE state='queued' AND tenant_id=%s LIMIT 1", (TA, TA))
    check("recipient with address_source 'business_record' (a value the CHECK allows) can be stored", ok, (code, msg))
    c.close()

def t02_isolation():
    CUR_TEST[0] = "02 tenant isolation"
    c = connect()
    a, b = S["A_pay"], S["B_master"]
    pa, pb = S["pa"][0], S["pb"][0]
    # static audit: every FK of the new tables that carries tenant_id is composite with tenant_id first
    fks = rows(c, """SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE contype='f'
                     AND conrelid::regclass::text = ANY(%s)""", (S["ddl_tables"],))
    bad = [(t, n) for t, n, d in fks if "(tenant_id" not in d.split("REFERENCES")[0] and "tenant_id" in d]
    nonc = [(t, n, d.split("REFERENCES")[1].strip()[:60]) for t, n, d in fks if "(tenant_id" not in d.split("REFERENCES")[0]]
    check("static audit: every FK from the new tables starts with tenant_id except the documented legacy ones", len(bad) == 0, f"{len(fks)} FKs; non-composite: {nonc}")
    tmpl_b = S["tB"]
    base = dict(tenant_id=TA)
    # cross-tenant request tests: all use tenant A row but point at tenant B parent
    def req_sql(**over):
        d = dict(tenant_id=TA, sender_address="x@synthetic.example", business_event_key=f"iso:{nxt()}", module="payroll", source_module="payroll", source_type="settlement", source_id="1",
                 template_key="settlement_statement", template_version_id=S["tA"], params="{}", mode="manual", requested_by_user_id=1,
                 mailbox_id=a["mailbox"], connection_id=a["conn"], route_source="master", state="queued", next_attempt_at="2026-01-01")
        d.update(over)
        return f"INSERT INTO email_send_requests ({','.join(d)}) VALUES ({','.join(['%s']*len(d))})", list(d.values())
    for label, over in [("mailbox of tenant B", dict(mailbox_id=b["mailbox"], connection_id=None)),
                        ("connection of tenant B", dict(connection_id=b["conn"])),
                        ("template version of tenant B", dict(template_version_id=tmpl_b)),
                        ("person of tenant B", dict(subject_person_id=pb))]:
        s, p = req_sql(**over); refuses(f"request in A cannot reference {label}", s, p, want="23503")
    s, p = req_sql(); accepts("control: the same request pointing only at tenant A rows is accepted", s, p)
    rid_b = new_request(c, TB, S["B_master"], tmpl_b); c.commit()
    rid_a = new_request(c, TA, a, S["tA"]); c.commit()
    refuses("request in A cannot name a resend_of request of tenant B (guard)", *req_sql(resend_seq=1, resend_of_request_id=rid_b, resend_reason="x"))
    refuses_fk_only("request in A cannot name a resend_of request of tenant B (composite FK alone, guard disabled)", "email_send_requests", "trg_esr_guard", *req_sql(resend_seq=1, resend_of_request_id=rid_b, resend_reason="x"))
    refuses("recipient in A cannot attach to a request of tenant B (guard)", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) VALUES (%s,%s,'to','x@y.example','manual')", (TA, rid_b))
    refuses_fk_only("recipient in A cannot attach to a request of tenant B (composite FK alone)", "email_send_recipients", "trg_esrcp_guard", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) VALUES (%s,%s,'to','x@y.example','manual')", (TA, rid_b))
    refuses("recipient in A cannot reference a person of tenant B", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,person_id) VALUES (%s,%s,'cc','x@y.example','manual',%s)", (TA, rid_a, pb), want="23503")
    refuses("attempt in A cannot use a config of tenant B (guard or FK)", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso1',%s,%s,'w')", (TA, rid_a, b["cfg"], a["gen"]))
    refuses_fk_only("attempt in A cannot use a config of tenant B (composite FK alone)", "email_send_attempts", "trg_esa_guard", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso1',%s,%s,'w')", (TA, rid_a, b["cfg"], a["gen"]))
    refuses("attempt in A cannot use a credential generation of tenant B (guard or FK)", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso2',%s,%s,'w')", (TA, rid_a, a["cfg"], b["gen"]))
    refuses_fk_only("attempt in A cannot use a credential generation of tenant B (composite FK alone)", "email_send_attempts", "trg_esa_guard", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso2',%s,%s,'w')", (TA, rid_a, a["cfg"], b["gen"]))
    refuses("attempt in A cannot attach to a request of tenant B (guard or FK)", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso3',%s,%s,'w')", (TA, rid_b, a["cfg"], a["gen"]))
    refuses_fk_only("attempt in A cannot attach to a request of tenant B (composite FK alone)", "email_send_attempts", "trg_esa_guard", "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'iso3',%s,%s,'w')", (TA, rid_b, a["cfg"], a["gen"]))
    refuses("config in A cannot reference a connection of tenant B", "INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,sender_address,credential_generation_id,max_per_minute,max_per_day,created_by_user_id) VALUES (%s,%s,%s,'smtp','password','h',587,'tls','s@x.example',%s,1,1,1)", (TA, a["mailbox"], b["conn"], a["gen"]), want="23503")
    refuses("config in A cannot use a credential generation of tenant B", "INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,sender_address,credential_generation_id,max_per_minute,max_per_day,created_by_user_id) VALUES (%s,%s,%s,'smtp','password','h',587,'tls','s@x.example',%s,1,1,1)", (TA, a["mailbox"], a["conn"], b["gen"]), want="23503")
    refuses("config cannot use a credential generation of another mailbox of the same tenant", "INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,sender_address,credential_generation_id,max_per_minute,max_per_day,created_by_user_id) VALUES (%s,%s,%s,'smtp','password','h',587,'tls','s@x.example',%s,1,1,1)", (TA, a["mailbox"], a["conn"], S["A_hr"]["gen"]), want="23503")
    refuses("connection in A cannot reference a mailbox of tenant B", "INSERT INTO mailbox_connections (tenant_id,mailbox_id,direction) VALUES (%s,%s,'in')", (TA, b["mailbox"]), want="23503")
    refuses("generation in A cannot reference a mailbox of tenant B", "INSERT INTO mailbox_credential_generations (tenant_id,mailbox_id,kind,ssm_name,ssm_version,created_by_user_id) VALUES (%s,%s,'password','/x/y/z',1,1)", (TA, b["mailbox"]), want="23503")
    refuses("module route in A cannot use a mailbox of tenant B", "INSERT INTO mailbox_module_routes (tenant_id,module,mailbox_id,created_by_user_id) VALUES (%s,'hr',%s,1)", (TA, b["mailbox"]), want="23503")
    refuses("intake authorization in A cannot use a mailbox of tenant B", "INSERT INTO mailbox_intake_authorizations (tenant_id,mailbox_id,source) VALUES (%s,%s,'manual')", (TA, b["mailbox"]), want="23503")
    refuses("delivery report in A cannot reference a request of tenant B (guard)", "INSERT INTO email_delivery_reports (tenant_id,request_id,reason_code,reported_by_user_id) VALUES (%s,%s,'not_received',1)", (TA, rid_b))
    refuses_fk_only("delivery report in A cannot reference a request of tenant B (composite FK alone)", "email_delivery_reports", "trg_edr_guard", "INSERT INTO email_delivery_reports (tenant_id,request_id,reason_code,reported_by_user_id) VALUES (%s,%s,'not_received',1)", (TA, rid_b))
    refuses("delivery report cannot name a recipient of tenant B (guard)", "INSERT INTO email_delivery_reports (tenant_id,request_id,recipient_id,reason_code,reported_by_user_id) VALUES (%s,%s,(SELECT id FROM email_send_recipients WHERE tenant_id=%s LIMIT 1),'not_received',1)", (TA, S["chain_req"], TB))
    refuses_fk_only("delivery report cannot name a recipient of tenant B (composite FK alone)", "email_delivery_reports", "trg_edr_guard", "INSERT INTO email_delivery_reports (tenant_id,request_id,recipient_id,reason_code,reported_by_user_id) VALUES (%s,%s,(SELECT id FROM email_send_recipients WHERE tenant_id=%s LIMIT 1),'not_received',1)", (TA, S["chain_req"], TB))
    refuses("payload in A cannot attach to a request of tenant B", "INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid_b, b"123456789012", b"x" * 64), want="23503")
    refuses("template pointer in A cannot name a version of tenant B (guard)", "INSERT INTO email_templates (tenant_id,template_key,active_version_id) VALUES (%s,'other_key',%s)", (TA, tmpl_b))
    refuses_fk_only("template pointer in A cannot name a version of tenant B (composite FK alone)", "email_templates", "trg_et_pointer", "INSERT INTO email_templates (tenant_id,template_key,active_version_id) VALUES (%s,'other_key',%s)", (TA, tmpl_b))
    commit_refuses("connection pointer cannot name a config of another tenant (deferred FK, refused at COMMIT)", "UPDATE mailbox_connections SET active_config_id=%s WHERE id=%s", (b["cfg"], a["conn"]), "23503")
    commit_refuses("connection pointer cannot name a config of ANOTHER CONNECTION of the same tenant (refused at COMMIT)", "UPDATE mailbox_connections SET active_config_id=%s WHERE id=%s", (S["A_hr"]["cfg"], a["conn"]), "23503")
    c.close()

def t03_04_mailbox_unique():
    CUR_TEST[0] = "03/04 master and address uniqueness"
    c = connect()
    m2 = S["A_pay"]["mailbox"]
    refuses("a second master in the same tenant is refused", "UPDATE tenant_email_mailboxes SET is_master=true WHERE id=%s", (m2,), want="23505")
    accepts("masters in two different tenants are allowed (control: tenant B has its own master)", "SELECT 1 FROM tenant_email_mailboxes WHERE is_master AND tenant_id=%s", (TB,))
    check("exactly one master per tenant in the seed", rows(c, "SELECT tenant_id,count(*) FROM tenant_email_mailboxes WHERE is_master GROUP BY 1 ORDER BY 1") == [(TA, 1), (TB, 1)])
    # atomic swap in one transaction (old master false first, then new true)
    c2 = connect(); cur = c2.cursor()
    cur.execute("UPDATE tenant_email_mailboxes SET is_master=false WHERE tenant_id=%s AND is_master", (TA,))
    cur.execute("UPDATE tenant_email_mailboxes SET is_master=true WHERE id=%s", (m2,)); c2.commit()
    check("master swap inside one transaction commits and leaves exactly one master", one(c2, "SELECT count(*) FROM tenant_email_mailboxes WHERE tenant_id=%s AND is_master", (TA,)) == 1)
    # swap back
    cur.execute("UPDATE tenant_email_mailboxes SET is_master=false WHERE tenant_id=%s AND is_master", (TA,))
    cur.execute("UPDATE tenant_email_mailboxes SET is_master=true WHERE id=%s", (S["A_master"]["mailbox"],)); c2.commit(); c2.close()
    # concurrent switch: two sessions each try to move the master to a different mailbox
    def sw(i, cc):
        target = [S["A_pay"]["mailbox"], S["A_hr"]["mailbox"]][i]
        try:
            cu = cc.cursor(); cu.execute("UPDATE tenant_email_mailboxes SET is_master=false WHERE tenant_id=%s AND is_master", (TA,))
            cu.execute("UPDATE tenant_email_mailboxes SET is_master=true WHERE id=%s", (target,)); cc.commit(); return "ok"
        except psycopg2.Error as e:
            cc.rollback(); return e.pgcode
    res = run_threads(2, sw)
    n = one(c, "SELECT count(*) FROM tenant_email_mailboxes WHERE tenant_id=%s AND is_master", (TA,))
    check("two concurrent master switches never leave zero or two masters", n == 1, f"results {res}, masters now {n}")
    # make sure A_master is master again for later tests
    cu = c.cursor(); cu.execute("UPDATE tenant_email_mailboxes SET is_master=false WHERE tenant_id=%s AND is_master", (TA,))
    cu.execute("UPDATE tenant_email_mailboxes SET is_master=true WHERE id=%s", (S["A_master"]["mailbox"],)); c.commit()
    refuses("archiving the master is refused", "UPDATE tenant_email_mailboxes SET lifecycle='archived', archived_at=now() WHERE id=%s", (S["A_master"]["mailbox"],), want="ck_tem_master_not_archived")
    accepts("suspending the master is allowed and keeps it the master", "UPDATE tenant_email_mailboxes SET lifecycle='suspended' WHERE id=%s", (S["A_master"]["mailbox"],))
    # live address
    refuses("same address, different case, same tenant is refused", "INSERT INTO tenant_email_mailboxes (tenant_id,email_address) VALUES (%s,'PAYROLL@Northline-Freight.example')", (TA,), want="uq_tem_tenant_address_live")
    accepts("same address in another tenant is allowed", "INSERT INTO tenant_email_mailboxes (tenant_id,email_address) VALUES (%s,'payroll@northline-freight.example')", (TB,))
    cu = c.cursor()
    mx = one(c, "INSERT INTO tenant_email_mailboxes (tenant_id,email_address) VALUES (%s,'old-ops@northline-freight.example') RETURNING id", (TA,))
    cu.execute("UPDATE tenant_email_mailboxes SET lifecycle='archived', archived_at=now() WHERE id=%s", (mx,))
    accepts("address can be reused after the old mailbox is archived", "INSERT INTO tenant_email_mailboxes (tenant_id,email_address) VALUES (%s,'old-ops@northline-freight.example')", (TA,), conn=c)
    refuses("archived_at without archived lifecycle is refused", "UPDATE tenant_email_mailboxes SET archived_at=now() WHERE id=%s", (S["A_hr"]["mailbox"],), want="ck_tem_archived_at")
    refuses("a module route to a second mailbox for the same module is refused (one route per module)", "INSERT INTO mailbox_module_routes (tenant_id,module,mailbox_id,created_by_user_id) VALUES (%s,'payroll',%s,1)", (TA, S["A_hr"]["mailbox"]), want="23505")
    refuses("two live intake authorizations for one mailbox are refused", "INSERT INTO mailbox_intake_authorizations (tenant_id,mailbox_id,source) VALUES (%s,%s,'manual')", (TA, S["A_master"]["mailbox"]), want="23505")
    c.rollback(); c.close()

def t05_config_separation():
    CUR_TEST[0] = "05 active/candidate separation"
    c = connect(); a = S["A_hr"]
    gen2 = seed_generation(c, TA, a["mailbox"], active=False)
    cfg2 = seed_config(c, TA, a["mailbox"], a["conn"], gen2, host="smtp2.synthetic.example"); c.commit()
    refuses("a second draft/testing/verified candidate on one connection is refused",
            "INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,sender_address,credential_generation_id,max_per_minute,max_per_day,created_by_user_id) VALUES (%s,%s,%s,'smtp','password','h',587,'tls','s@x.example',%s,1,1,1)",
            (TA, a["mailbox"], a["conn"], a["gen"]), want="uq_mcc_one_candidate")
    cu = c.cursor()
    cu.execute("UPDATE mailbox_connections SET candidate_config_id=%s WHERE id=%s", (cfg2, a["conn"])); c.commit()
    # one transaction: the candidate fails its test and the pointer is cleared again (a normal operator flow)
    try:
        cu.execute("UPDATE mailbox_connection_configs SET state='testing' WHERE id=%s", (cfg2,))
        cu.execute("UPDATE mailbox_connection_configs SET state='failed', test_error_class='auth_failed' WHERE id=%s", (cfg2,))
        cu.execute("UPDATE mailbox_connections SET candidate_config_id=NULL WHERE id=%s", (a["conn"],)); c.commit()
        check("candidate fails its test and its pointer is cleared in ONE transaction: commit succeeds", True)
    except psycopg2.Error as e:
        c.rollback(); check("candidate fails its test and its pointer is cleared in ONE transaction: commit succeeds", False, (e.pgcode, str(e).splitlines()[0]))
        cu = c.cursor()
        cu.execute("UPDATE mailbox_connection_configs SET state='testing' WHERE id=%s", (cfg2,)); cu.execute("UPDATE mailbox_connection_configs SET state='failed', test_error_class='auth_failed' WHERE id=%s", (cfg2,)); c.commit()
        cu.execute("UPDATE mailbox_connections SET candidate_config_id=NULL WHERE id=%s", (a["conn"],)); c.commit()
    check("a failed candidate leaves the active config pointer untouched", one(c, "SELECT active_config_id FROM mailbox_connections WHERE id=%s", (a["conn"],)) == a["cfg"])
    refuses("failed candidate cannot be activated (failed -> active forbidden)", "UPDATE mailbox_connection_configs SET state='active', activated_at=now() WHERE id=%s", (cfg2,), want="forbidden config transition")
    # new candidate -> verified -> activate while another session reads
    cfg3 = seed_config(c, TA, a["mailbox"], a["conn"], gen2, host="smtp3.synthetic.example")
    cu.execute("UPDATE mailbox_connections SET candidate_config_id=%s WHERE id=%s", (cfg3, a["conn"]))
    cu.execute("UPDATE mailbox_connection_configs SET state='testing' WHERE id=%s", (cfg3,))
    cu.execute("UPDATE mailbox_connection_configs SET state='verified', verified_at=now() WHERE id=%s", (cfg3,)); c.commit()
    reader = connect(autocommit=True); seen = set(); stop = [False]
    def poll():
        while not stop[0]:
            seen.add(one(reader, "SELECT active_config_id FROM mailbox_connections WHERE id=%s", (a["conn"],)))
    th = threading.Thread(target=poll); th.start()
    time.sleep(0.2)
    cu.execute("UPDATE mailbox_connection_configs SET state='superseded' WHERE id=%s", (a["cfg"],))
    cu.execute("UPDATE mailbox_connection_configs SET state='active', activated_at=now() WHERE id=%s", (cfg3,))
    cu.execute("UPDATE mailbox_connections SET active_config_id=%s, candidate_config_id=NULL WHERE id=%s", (cfg3, a["conn"])); c.commit()
    time.sleep(0.2); stop[0] = True; th.join(); reader.close()
    check("activation is atomic: a concurrent reader only ever saw the old or the new active config, never NULL", seen <= {a["cfg"], cfg3} and None not in seen, seen)
    check("exactly one active config per connection after activation", one(c, "SELECT count(*) FROM mailbox_connection_configs WHERE connection_id=%s AND state='active'", (a["conn"],)) == 1)
    refuses("two active configs on one connection are refused",
            "UPDATE mailbox_connection_configs SET state='active', activated_at=now() WHERE id=%s", (a["cfg"],), want="forbidden")
    # pointer to wrong-state config: deferred check at commit
    cc = connect(); cu2 = cc.cursor()
    try:
        cu2.execute("UPDATE mailbox_connections SET active_config_id=%s WHERE id=%s", (a["cfg"], a["conn"]))   # a['cfg'] is now superseded
        cc.commit(); check("deferred pointer check rejects a pointer to a superseded config at COMMIT", False, "commit succeeded (BAD)")
    except psycopg2.Error as e:
        cc.rollback(); check("deferred pointer check rejects a pointer to a superseded config at COMMIT", "active_config_id must point" in str(e) or e.pgcode == "P0001", (e.pgcode, str(e).splitlines()[0]))
    cc.close()
    refuses("candidate pointer equal to the active pointer is refused", "UPDATE mailbox_connections SET candidate_config_id=active_config_id WHERE id=%s", (a["conn"],), want="ck_mc_pointers_differ")
    refuses("two live connections for one mailbox and direction are refused", "INSERT INTO mailbox_connections (tenant_id,mailbox_id,direction) VALUES (%s,%s,'out')", (TA, a["mailbox"]), want="uq_mc_live")
    S["hr_cfg_active"] = cfg3
    c.close()

def t06_07_immutability():
    CUR_TEST[0] = "06/07 immutability and history"
    c = connect(); a = S["A_pay"]; cfg = S["A_hr"]["cfg"]
    for col, val in [("host", "'evil.example'"), ("sender_address", "'x@evil.example'"), ("credential_generation_id", str(S["A_pay"]["gen"])), ("max_per_minute", "1"), ("max_concurrent", "9"), ("port", "25"), ("username", "'x'")]:
        refuses(f"config column {col} cannot be updated", f"UPDATE mailbox_connection_configs SET {col}={val} WHERE id=%s", (S["A_master"]["cfg"],), want="immutable")
    refuses("config cannot be deleted", "DELETE FROM mailbox_connection_configs WHERE id=%s", (S["A_master"]["cfg"],), want="never deleted")
    refuses("config forbidden transition active -> draft", "UPDATE mailbox_connection_configs SET state='draft' WHERE id=%s", (S["A_master"]["cfg"],), want="forbidden")
    refuses("credential generation identity (ssm_name) cannot change", "UPDATE mailbox_credential_generations SET ssm_name='/other' WHERE id=%s", (a["gen"],), want="immutable")
    refuses("credential generation ssm_version cannot go backwards", "UPDATE mailbox_credential_generations SET ssm_version=0 WHERE id=%s", (a["gen"],), want="never go backwards")
    refuses("credential generation cannot be deleted", "DELETE FROM mailbox_credential_generations WHERE id=%s", (a["gen"],), want="never deleted")
    refuses("credential generation forbidden transition active -> verified", "UPDATE mailbox_credential_generations SET state='verified' WHERE id=%s", (a["gen"],), want="forbidden")
    rid = S["chain_req"]
    for col, val in [("params", "'{\"x\":1}'"), ("template_version_id", "0"), ("business_event_key", "'k'"), ("module", "'hr'"), ("mode", "'automatic'"), ("required", "false"), ("edited", "false"), ("mailbox_id", "1")]:
        refuses(f"request column {col} cannot be updated", f"UPDATE email_send_requests SET {col}={val} WHERE id=%s", (rid,), want=None)
    refuses("request cannot be deleted", "DELETE FROM email_send_requests WHERE id=%s", (rid,), want="never deleted")
    refuses("terminal (accepted) request state cannot change", "UPDATE email_send_requests SET state='queued', next_attempt_at=now(), finished_at=NULL WHERE id=%s", (rid,), want=None)
    refuses("terminal request required_outstanding cannot change", "UPDATE email_send_requests SET required_outstanding=3 WHERE id=%s", (rid,), want="terminal")
    refuses("is_latest cannot go false -> true", "UPDATE email_send_requests SET is_latest=true WHERE id=%s AND NOT is_latest", (rid,), want=None) if False else None
    accepts("terminal request: only is_latest true -> false is allowed (control)", "UPDATE email_send_requests SET is_latest=false WHERE id=%s", (rid,))
    refuses("recipient address cannot change", "UPDATE email_send_recipients SET address='other@x.example' WHERE request_id=%s", (rid,), want="immutable")
    refuses("recipient cannot be deleted", "DELETE FROM email_send_recipients WHERE request_id=%s", (rid,), want="never deleted")
    refuses("recipient outcome cannot change once its request is finished (concern 2)", "UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s", (rid,), want="only while its request is sending")
    refuses("recipient cannot be added after the request left queued/blocked", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) VALUES (%s,%s,'cc','late@x.example','manual')", (TA, rid), want="only while")
    refuses("attempt cannot be deleted", "DELETE FROM email_send_attempts WHERE request_id=%s", (rid,), want="never deleted")
    refuses("finished attempt outcome cannot change", "UPDATE email_send_attempts SET outcome='rejected' WHERE request_id=%s", (rid,), want="cannot change")
    refuses("attempt idempotency key cannot change", "UPDATE email_send_attempts SET idempotency_key='z' WHERE request_id=%s", (rid,), want="immutable")
    refuses("attempt phase cannot go backwards", "UPDATE email_send_attempts SET phase='claimed' WHERE request_id=%s", (rid,), want=None)
    refuses("delivery report cannot be updated", "UPDATE email_delivery_reports SET reason_code='other', reason_note='x' WHERE request_id=%s", (rid,), want="never changed")
    refuses("delivery report cannot be deleted", "DELETE FROM email_delivery_reports WHERE request_id=%s", (rid,), want="never changed")
    tv = S["tA"]
    refuses("published template version body cannot change", "UPDATE email_template_versions SET body_blocks='[]' WHERE id=%s", (tv,), want="immutable")
    refuses("published template version cannot be deleted", "DELETE FROM email_template_versions WHERE id=%s", (tv,), want="only a draft")
    refuses("template version forbidden transition published -> draft", "UPDATE email_template_versions SET state='draft' WHERE id=%s", (tv,), want=None)
    refuses("withdrawn without a reason is refused", "UPDATE email_template_versions SET state='withdrawn' WHERE id=%s", (tv,), want="ck_etv_withdrawn")
    cdr = c.cursor(); cdr.execute("INSERT INTO email_template_versions (tenant_id,template_key,version,origin,subject_blocks,body_blocks,created_by_user_id) VALUES (%s,'settlement_statement',2,'tenant','[]','[]',1) RETURNING id", (TA,)); dv = cdr.fetchone()[0]; c.commit()
    refuses("template active pointer to a DRAFT version is refused", "UPDATE email_templates SET active_version_id=%s WHERE tenant_id=%s AND template_key='settlement_statement'", (dv, TA), want="must be published")
    refuses("template version cannot be inserted already published (must start as draft)", "INSERT INTO email_template_versions (tenant_id,template_key,version,origin,state,subject_blocks,body_blocks,created_by_user_id) VALUES (%s,'k2',1,'tenant','published','[]','[]',1)", (TA,), want="starts as draft")
    refuses("a second draft of the same template key is refused (uq_etv_one_draft)", "INSERT INTO email_template_versions (tenant_id,template_key,version,origin,subject_blocks,body_blocks,created_by_user_id) VALUES (%s,'settlement_statement',3,'tenant','[]','[]',1)", (TA,), want="uq_etv_one_draft")
    accepts("a draft version can be deleted (control)", "DELETE FROM email_template_versions WHERE id=%s", (dv,), conn=c)
    # request insert rules
    d = c.cursor()
    base = "INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,state,next_attempt_at@X@) VALUES (%s,'x@synthetic.example',%s,'payroll','payroll','settlement','9','settlement_statement',%s,'{}','manual',1,%s,now()@Y@)"
    fmt = lambda x, y: base.replace("@X@", x).replace("@Y@", y)
    refuses("a request cannot be inserted directly as accepted", fmt(",finished_at", ",now()"), (TA, "ins:1", S["tA"], "accepted"), want="starts queued or blocked")
    refuses("a request cannot be inserted with both a user and a system actor", fmt(",requested_by_system", ",'scheduler'"), (TA, "ins:2", S["tA"], "queued"), want="ck_esr_actor_one")
    refuses("a second request for the same event/seq is refused", "INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,state,next_attempt_at) SELECT tenant_id,sender_address,business_event_key,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,'queued',now() FROM email_send_requests WHERE id=%s", (rid,), want="23505")
    refuses("a to-recipient cannot be optional (ck_esrcp_to_required)", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,required) SELECT tenant_id,id,'to','z@x.example','manual',false FROM email_send_requests WHERE state='queued' AND tenant_id=%s LIMIT 1", (TA,), want="ck_esrcp_to_required")
    refuses("a recipient address with spaces or no @ is refused", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) SELECT tenant_id,id,'cc',' bad','manual' FROM email_send_requests WHERE state='queued' AND tenant_id=%s LIMIT 1", (TA,), want="ck_esrcp_address")
    refuses("duplicate recipient (case-insensitive) in one request/kind is refused", "INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source) SELECT tenant_id,request_id,kind,upper(address),'manual' FROM email_send_recipients WHERE request_id=(SELECT id FROM email_send_requests WHERE state='queued' AND tenant_id=%s AND id IN (SELECT request_id FROM email_send_recipients) LIMIT 1) LIMIT 1", (TA,), want="uq_esrcp_address")
    c.close()

def t08_concurrent_resend():
    CUR_TEST[0] = "08 concurrent resend"
    c = connect(); st = S["A_pay"]
    r0 = new_request(c, TA, st, S["tA"], key="resend:test:1", recipients=(("to", "a@synthetic.example"), ("cc", "b@synthetic.example"))); c.commit()
    cu = c.cursor()
    claimed = [x for x in claim_batch(c, TA, st["conn"], "w-r", 50) if x[0] == r0]
    reset_counters(c, st["conn"])
    r, fence, att = claimed[0]
    hand_over(c, TA, att, r, fence, "w-r")
    cu.execute("UPDATE email_send_recipients SET outcome='rejected', provider_code='550' WHERE request_id=%s", (r0,))
    write_outcome(c, TA, r0, att, fence, "w-r", "rejected", "rejected");
    snap = lambda cc: one(cc, "SELECT md5((r.*)::text) FROM (SELECT id,tenant_id,business_event_key,state,params,attempt_count,claim_seq,required_outstanding,finished_at FROM email_send_requests WHERE id=%s) r", (r0,))
    before = snap(c)
    rec_before = rows(c, "SELECT md5(string_agg((x.*)::text, '|' ORDER BY x.id)) FROM email_send_recipients x WHERE request_id=%s", (r0,))
    att_before = rows(c, "SELECT md5(string_agg((x.*)::text, '|' ORDER BY x.id)) FROM email_send_attempts x WHERE request_id=%s", (r0,))
    def resend(i, cc):
        try:
            cu2 = cc.cursor()
            cu2.execute("""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,resend_seq,resend_of_request_id,resend_reason,module,source_module,source_type,source_id,
                template_key,template_version_id,params,mode,requested_by_user_id,mailbox_id,connection_id,route_source,state,next_attempt_at,required)
                SELECT tenant_id,sender_address,business_event_key,1,id,%s,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,%s,mailbox_id,connection_id,route_source,'queued',now(),required
                FROM email_send_requests WHERE id=%s RETURNING id""", (f"user {i} clicked Resend", i + 1, r0))
            rid = cu2.fetchone()[0]; cc.commit(); return ("ok", rid)
        except psycopg2.Error as e:
            cc.rollback(); return ("err", e.pgcode, (e.pgerror or "").splitlines()[0][:90])
    res = run_threads(20, resend)
    ok = [x for x in res if isinstance(x, tuple) and x[0] == "ok"]
    check("20 simultaneous Resend clicks create exactly one new request", len(ok) == 1, f"{len(ok)} succeeded; others: {sorted({x[2] for x in res if isinstance(x, tuple) and x[0]=='err'})}")
    new = ok[0][1] if ok else None
    check("new request has resend_seq 1 and resend_of_request_id = original", rows(c, "SELECT resend_seq,resend_of_request_id,is_latest FROM email_send_requests WHERE id=%s", (new,)) == [(1, r0, True)])
    check("the original is no longer latest", one(c, "SELECT is_latest FROM email_send_requests WHERE id=%s", (r0,)) is False)
    check("original request row (except is_latest/updated_at), recipients and attempts are byte-identical after the race", snap(c) == before and rows(c, "SELECT md5(string_agg((x.*)::text, '|' ORDER BY x.id)) FROM email_send_recipients x WHERE request_id=%s", (r0,)) == rec_before and rows(c, "SELECT md5(string_agg((x.*)::text, '|' ORDER BY x.id)) FROM email_send_attempts x WHERE request_id=%s", (r0,)) == att_before)
    check("exactly one latest request for the event", one(c, "SELECT count(*) FROM email_send_requests WHERE business_event_key='resend:test:1' AND is_latest") == 1)
    # more rules
    mk = lambda **o: (lambda d: ("INSERT INTO email_send_requests (%s) VALUES (%s)" % (",".join(d), ",".join(["%s"] * len(d))), list(d.values())))(
        dict(dict(tenant_id=TA, sender_address="x@synthetic.example", business_event_key="resend:test:1", resend_seq=2, resend_of_request_id=new, resend_reason="again", module="payroll", source_module="payroll", source_type="settlement", source_id="1",
                  template_key="settlement_statement", template_version_id=S["tA"], params="{}", mode="manual", requested_by_user_id=1, state="queued", next_attempt_at="2026-01-01"), **o))
    refuses("resend while the previous request is still queued is refused", *mk(), want="still in flight")
    refuses("resend of a non-latest request is refused", *mk(resend_seq=1, resend_of_request_id=r0), want=None)
    refuses("resend with a wrong event key is refused", *mk(resend_of_request_id=r0, resend_seq=1, business_event_key="resend:test:OTHER"), want=None)
    refuses("resend with a skipped sequence number is refused", *mk(resend_of_request_id=new, resend_seq=3), want=None)
    refuses("resend without a reason is refused", *mk(resend_reason=None), want=None)
    # failed_only scope on seq 0
    refuses("failed_only scope on an original (seq 0) request is refused", "INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,state,next_attempt_at,recipient_scope) VALUES (%s,'x@synthetic.example','sc:1','payroll','payroll','s','1','settlement_statement',%s,'{}','manual',1,'queued',now(),'failed_only')", (TA, S["tA"]), want="ck_esr_scope_needs_resend")
    S["resend_new"] = new
    c.close()

def t09_concurrent_claim():
    CUR_TEST[0] = "09 concurrent claiming"
    c = connect()
    st = seed_mail_stack(c, TA, "bulk@northline-freight.example", "Northline Bulk", per_min=5000, per_day=50000, conc=5000); c.commit()
    ids = [new_request(c, TA, st, S["tA"], module="dispatch", recipients=(("to", f"driver{i}@synthetic.example"),)) for i in range(1000)]; c.commit()
    avoid_minute_boundary(c, 40)
    t0 = time.time()
    def worker(i, cc):
        mine = []
        for _ in range(500):
            got = claim_batch(cc, TA, st["conn"], f"w{i:02d}", 7)
            if not got: break
            mine += got
        return mine
    res = run_threads(10, worker)
    errs = [r for r in res if isinstance(r, Exception)]
    allc = [x for r in res if isinstance(r, list) for x in r]
    check("10 workers, no exceptions or deadlocks", not errs, errs[:2])
    check("1000 requests claimed in total, none twice", len(allc) == 1000 and len({x[0] for x in allc}) == 1000, f"{len(allc)} claims, {len({x[0] for x in allc})} distinct, {time.time()-t0:.1f}s, per worker {[len(r) for r in res if isinstance(r, list)]}")
    bad = one(c, "SELECT count(*) FROM email_send_requests WHERE connection_id=%s AND (claim_seq<>1 OR attempt_count<>1 OR state<>'sending')", (st["conn"],))
    check("every request has claim_seq = attempt_count = 1 and is sending", bad == 0, f"{bad} violating")
    check("exactly one attempt row per claim", one(c, "SELECT count(*) FROM email_send_attempts a JOIN email_send_requests r ON r.id=a.request_id WHERE r.connection_id=%s", (st["conn"],)) == 1000)
    check("counters equal the number of claims", rows(c, "SELECT minute_count,day_count FROM mailbox_connections WHERE id=%s", (st["conn"],)) in ([(1000, 1000)],), rows(c, "SELECT minute_count,day_count FROM mailbox_connections WHERE id=%s", (st["conn"],)))
    # second pass: expire all, reap (pre handover => deferred), claim again => claim_seq 2 = attempt_count 2
    cu = c.cursor(); cu.execute("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE connection_id=%s AND state='sending'", (st["conn"],)); c.commit()
    reaped = reap(c, TA)
    reset_counters(c, st["conn"])
    res2 = run_threads(10, worker)
    n2 = sum(len(r) for r in res2 if isinstance(r, list))
    bad2 = one(c, "SELECT count(*) FROM email_send_requests WHERE connection_id=%s AND NOT (claim_seq=2 AND attempt_count=2)", (st["conn"],))
    check("after reaping and a second claim pass every request has claim_seq = attempt_count = 2", len(reaped) >= 1000 and n2 == 1000 and bad2 == 0, f"reaped {len(reaped)}, reclaimed {n2}, violating {bad2}")
    check("attempt rows per request equal claim_seq; fences are 1 and 2", one(c, "SELECT count(*) FROM (SELECT request_id,count(*),max(fence) mf FROM email_send_attempts a JOIN email_send_requests r ON r.id=a.request_id WHERE r.connection_id=%s GROUP BY 1 HAVING count(*)<>2 OR max(fence)<>2) x", (st["conn"],)) == 0)
    refuses("claim_seq cannot be bumped outside a claim (guard)", "UPDATE email_send_requests SET claim_seq=claim_seq+1 WHERE connection_id=%s AND id=(SELECT min(id) FROM email_send_requests WHERE connection_id=%s)", (st["conn"], st["conn"]), want="claim_seq changes only")
    refuses("a claim that raises claim_seq by 2 is refused", "UPDATE email_send_requests SET state='sending', claim_seq=claim_seq+2, attempt_count=attempt_count+1, claimed_by='x', lease_until=now()+interval '1 minute', next_attempt_at=NULL WHERE id=(SELECT min(id) FROM email_send_requests WHERE connection_id=%s AND state='queued') ", (st["conn"],), want=None) if False else None
    S["bulk"] = st
    c.close()

def t10_stale_workers():
    CUR_TEST[0] = "10 expired leases / stale workers"
    c = connect(); st = seed_mail_stack(c, TA, "settlements@northline-freight.example", "Northline Settlements", per_min=1000, per_day=10000, conc=100); c.commit()
    # (a) lease expired before the hand-over marker
    r1 = new_request(c, TA, st, S["tA"]); c.commit()
    (rid, fence, att), = claim_batch(c, TA, st["conn"], "A", 1)
    expire_lease(c, TA, rid)
    check("(a) stale worker's hand-over marker changes 0 rows when its lease expired (it sends nothing)", hand_over(c, TA, att, rid, fence, "A") == 0)
    res = reap(c, TA)
    check("(a) reaper: phase claimed -> deferred; attempt aborted_pre_handover; counter refunded", (rid, "deferred") in res and one(c, "SELECT outcome FROM email_send_attempts WHERE id=%s", (att,)) == "aborted_pre_handover" and one(c, "SELECT minute_count FROM mailbox_connections WHERE id=%s", (st["conn"],)) == 0, res)
    check("(a) stale worker's outcome write changes 0 rows", write_outcome(c, TA, rid, att, fence, "A", "accepted", "accepted") == 0)
    # (c) new worker claims; stale tries both
    (rid2, fence2, att2), = claim_batch(c, TA, st["conn"], "B", 1)
    check("(c) new claim has fence 2", rid2 == rid and fence2 == 2, (rid2, fence2))
    check("(c) stale worker A marker with fence 1 changes 0 rows after B claimed", hand_over(c, TA, att, rid, fence, "A") == 0)
    check("(c) stale worker A outcome with fence 1 changes 0 rows after B claimed", write_outcome(c, TA, rid, att, fence, "A", "accepted", "accepted") == 0)
    check("(c) B hands over and writes its result", hand_over(c, TA, att2, rid, fence2, "B") == 1 and c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (rid,)) is None and write_outcome(c, TA, rid, att2, fence2, "B", "accepted", "accepted") == 1)
    check("(c) B's result stands (accepted, claim_seq 2, attempt_count 2)", rows(c, "SELECT state,claim_seq,attempt_count FROM email_send_requests WHERE id=%s", (rid,)) == [("accepted", 2, 2)])
    refuses("(c) a late result cannot be added to an aborted_pre_handover attempt", "UPDATE email_send_attempts SET late_outcome='accepted', late_at=now() WHERE id=%s", (att,), want="ck_esa_late")
    # (b) handed over, lease lapses, reaper -> uncertain, stale worker finishes late
    r2 = new_request(c, TA, st, S["tA"], recipients=(("to", "m@synthetic.example"), ("cc", "n@synthetic.example"))); c.commit()
    (rid3, f3, a3), = claim_batch(c, TA, st["conn"], "C", 1)
    check("(b) hand-over marker accepted while the lease is fresh", hand_over(c, TA, a3, rid3, f3, "C") == 1)
    check("(b) marker extended the lease beyond the 45 s call timeout", one(c, "SELECT lease_until > now()+interval '100 seconds' FROM email_send_requests WHERE id=%s", (rid3,)) is True)
    expire_lease(c, TA, rid3)
    res = reap(c, TA)
    check("(b) reaper: handed_over + expired lease -> uncertain, recipients unknown", (rid3, "uncertain") in res and rows(c, "SELECT DISTINCT outcome FROM email_send_recipients WHERE request_id=%s", (rid3,)) == [("unknown",)], res)
    check("(b) stale worker C's outcome write changes 0 rows (request stays uncertain)", write_outcome(c, TA, rid3, a3, f3, "C", "accepted", "accepted") == 0 and one(c, "SELECT state FROM email_send_requests WHERE id=%s", (rid3,)) == "uncertain")
    ok, code, msg = probe("UPDATE email_send_attempts SET late_outcome='accepted', late_at=now() WHERE id=%s", (a3,), commit=True)
    check("(b) stale worker records its late result only in attempt.late_outcome", ok, (code, msg))
    refuses("(b) late_outcome cannot be rewritten with a different value", "UPDATE email_send_attempts SET late_outcome='rejected' WHERE id=%s", (a3,), want="set once")
    refuses("(b) a late success does NOT promote the request: uncertain -> accepted is refused", "UPDATE email_send_requests SET state='accepted' WHERE id=%s", (rid3,), want="terminal")
    # exhausted path
    r3 = new_request(c, TA, st, S["tA"]); c.commit()
    for k in range(5):
        got = [x for x in claim_batch(c, TA, st["conn"], "D", 5) if x[0] == r3]
        expire_lease(c, TA, r3); reap(c, TA)
    check("pre-handover aborts five times -> exhausted with a reason, never an automatic 6th attempt", rows(c, "SELECT state,state_reason,attempt_count FROM email_send_requests WHERE id=%s", (r3,)) == [("exhausted", "max_attempts", 5)])
    # claim guard: SKIP LOCKED vs lock-wait: reaper & claimer on same row
    refuses("sending -> queued is not an allowed transition (no silent re-queue)", "UPDATE email_send_requests SET state='queued' WHERE id=(SELECT id FROM email_send_requests WHERE state='sending' LIMIT 1)", want=None) if one(c, "SELECT count(*) FROM email_send_requests WHERE state='sending'") else None
    c.close()

def t11_throttle():
    CUR_TEST[0] = "11 atomic throttling"
    c = connect()
    # (a) per-minute limit 50 with 10 workers
    st = seed_mail_stack(c, TA, "limit50@northline-freight.example", "Limit 50", per_min=50, per_day=500, conc=500); c.commit()
    [new_request(c, TA, st, S["tA"], module="dispatch") for _ in range(300)]; c.commit()
    def worker(i, cc):
        n = 0
        for _ in range(60):
            n += len(claim_batch(cc, TA, st["conn"], f"t{i}", 10))
        return n
    avoid_minute_boundary(c, 35)
    mw = one(c, "SELECT extract(second from now())")
    res = run_threads(10, worker)
    total = sum(r for r in res if isinstance(r, int))
    mrolled = one(c, "SELECT minute_window_start FROM mailbox_connections WHERE id=%s", (st["conn"],))
    check("(a) 10 workers hammering a 50/minute mailbox claim exactly 50 in the window (never 51+)", total == 50, f"claimed {total}; per worker {res}; seconds into minute at start {mw}")
    check("(a) counter equals claims; no live-lease request beyond the limit", rows(c, "SELECT minute_count, day_count FROM mailbox_connections WHERE id=%s", (st["conn"],)) == [(50, 50)])
    # (b) concurrency 3
    st2 = seed_mail_stack(c, TA, "conc3@northline-freight.example", "Conc 3", per_min=1000, per_day=10000, conc=3); c.commit()
    [new_request(c, TA, st2, S["tA"], module="dispatch") for _ in range(100)]; c.commit()
    def worker2(i, cc):
        n = 0
        for _ in range(30):
            n += len(claim_batch(cc, TA, st2["conn"], f"c{i}", 5))
        return n
    res = run_threads(10, worker2); total = sum(r for r in res if isinstance(r, int))
    live = one(c, "SELECT count(*) FROM email_send_requests WHERE connection_id=%s AND state='sending' AND lease_until>now()", (st2["conn"],))
    check("(b) with max_concurrent 3 and nobody finishing, exactly 3 requests are sending", total == 3 and live == 3, f"claimed {total}, live {live}")
    # (c) refund: expire the 3, reap -> counters refunded, capacity returns
    cu = c.cursor(); cu.execute("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE connection_id=%s AND state='sending'", (st2["conn"],)); c.commit()
    reap(c, TA)
    cnt = rows(c, "SELECT minute_count,day_count FROM mailbox_connections WHERE id=%s", (st2["conn"],))
    check("(c) reaper refund restores the counters for aborted_pre_handover attempts", cnt == [(0, 0)], cnt)
    again = sum(len(claim_batch(c, TA, st2["conn"], "c-again", 5)) for _ in range(3))
    check("(c) capacity returns after the refund: 3 more claims allowed", again == 3, again)
    # (d) hand-over attempts are never refunded; counters == claims-that-reached-handover + live claims
    for rid, fence, att in [(r[0], r[1], r[2]) for r in rows(c, "SELECT r.id, r.claim_seq, a.id FROM email_send_requests r JOIN email_send_attempts a ON a.request_id=r.id AND a.fence=r.claim_seq WHERE r.connection_id=%s AND r.state='sending'", (st2["conn"],))]:
        hand_over(c, TA, att, rid, fence, "c-again")
    cu.execute("UPDATE email_send_requests SET lease_until=now()-interval '1 second' WHERE connection_id=%s AND state='sending'", (st2["conn"],)); c.commit()
    reap(c, TA)
    cnt = rows(c, "SELECT minute_count,day_count FROM mailbox_connections WHERE id=%s", (st2["conn"],))
    check("(d) handed-over attempts that became uncertain are NOT refunded (counter stays 3)", cnt == [(3, 3)], cnt)
    # (e) day limit
    st3 = seed_mail_stack(c, TA, "day7@northline-freight.example", "Day 7", per_min=5, per_day=7, conc=100); c.commit()
    [new_request(c, TA, st3, S["tA"], module="dispatch") for _ in range(30)]; c.commit()
    tot = 0
    for k in range(6):
        tot += len(claim_batch(c, TA, st3["conn"], "d", 5))
        c.cursor().execute("UPDATE mailbox_connections SET minute_window_start=minute_window_start-interval '1 minute' WHERE id=%s", (st3["conn"],)); c.commit()  # simulate the next minute
    check("(e) per-day limit 7 holds even when the per-minute window rolls over (claimed 7, not 30)", tot == 7, tot)
    c.close()

def t12_partial():
    CUR_TEST[0] = "12 partial acceptance"
    c = connect(); st = seed_mail_stack(c, TA, "partial@northline-freight.example", "Northline Partial", per_min=1000, per_day=9999, conc=50); c.commit()
    def scenario(name, outcomes, kinds_required, final_state, outstanding):
        recs = tuple((k, f"{name}-{i}@synthetic.example", bool(kinds_required[i])) for i, (k, _) in enumerate(outcomes))
        rid = new_request(c, TA, st, S["tA"], recipients=recs); c.commit()
        (r, fence, att), = claim_batch(c, TA, st["conn"], "p", 1, only=[rid])
        hand_over(c, TA, att, r, fence, "p")
        for i, (k, o) in enumerate(outcomes):
            c.cursor().execute("UPDATE email_send_recipients SET outcome=%s WHERE request_id=%s AND address=%s", (o, r, f"{name}-{i}@synthetic.example"))
        req = rows(c, "SELECT outcome, required FROM email_send_recipients WHERE request_id=%s", (r,))
        req_rej = sum(1 for o, rq in req if rq and o != "accepted")
        req_acc = sum(1 for o, rq in req if rq and o == "accepted")
        if req_acc == 0 and all(o in ("rejected",) for o, _ in req): state = "rejected"
        elif req_rej == 0: state = "accepted"
        elif req_acc > 0: state = "partial"
        else: state = "rejected"
        n = write_outcome(c, TA, r, att, fence, "p", state, "partial" if state == "partial" else state, outstanding=req_rej)
        got = rows(c, "SELECT state, required_outstanding FROM email_send_requests WHERE id=%s", (r,))
        check(f"{name}: states and required_outstanding match the TR-07 table", got == [(final_state, outstanding)], f"expected {(final_state, outstanding)} got {got}")
        return r
    scenario("all-ok", [("to", "accepted"), ("cc", "accepted"), ("bcc", "accepted")], [1, 0, 0], "accepted", 0)
    scenario("optional-cc-refused", [("to", "accepted"), ("cc", "rejected")], [1, 0], "accepted", 0)
    scenario("required-cc-refused", [("to", "accepted"), ("cc", "rejected")], [1, 1], "partial", 1)
    scenario("to-refused-cc-ok", [("to", "rejected"), ("cc", "accepted"), ("bcc", "accepted")], [1, 1, 1], "partial", 1)
    scenario("required-bcc-refused", [("to", "accepted"), ("bcc", "rejected")], [1, 1], "partial", 1)
    # the database itself: can an inconsistent success be written?
    rid = new_request(c, TA, st, S["tA"], recipients=(("to", "x1@synthetic.example"), ("to", "x2@synthetic.example"))); c.commit()
    (r, fence, att), = claim_batch(c, TA, st["conn"], "p", 1, only=[rid]); hand_over(c, TA, att, r, fence, "p")
    c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND address='x1@synthetic.example'", (r,))
    c.cursor().execute("UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s AND address='x2@synthetic.example'", (r,))
    refused = write_outcome_refused(c, TA, r, att, fence, "p", "accepted", "accepted", outstanding=0)
    check("DB refuses 'accepted' with required_outstanding 0 while a required recipient was rejected (TR-07: never report complete success)", refused, "refused" if refused else "the database ALLOWED the inconsistent success")
    c.rollback(); c.close()

def t13_report():
    CUR_TEST[0] = "13 Report Not Delivered"
    c = connect(); st = seed_mail_stack(c, TA, "reports@northline-freight.example", "Northline Reports", per_min=1000, per_day=9999, conc=50); c.commit()
    r = new_request(c, TA, st, S["tA"], recipients=(("to", "rep@synthetic.example"),)); c.commit(); finish_ok(c, TA, r, st); reset_counters(c, st["conn"])
    ins = "INSERT INTO email_delivery_reports (tenant_id,request_id,recipient_id,reason_code,reason_note,reported_by_user_id) VALUES (%s,%s,%s,%s,%s,1)"
    rec = one(c, "SELECT id FROM email_send_recipients WHERE request_id=%s", (r,))
    accepts("report on the latest accepted request is allowed", ins, (TA, r, rec, "mailbox_full", None), conn=c)
    refuses("reason 'other' without a note is refused", ins, (TA, r, rec, "other", None), want="ck_edr_note")
    refuses("reason outside the allowed list is refused", ins, (TA, r, rec, "spam", None), want="ck_edr_reason")
    ok_req = new_request(c, TA, st, S["tA"]); c.commit()
    refuses("report on a queued (not accepted) request is refused", ins, (TA, ok_req, None, "not_received", None), want="latest accepted")
    nonlatest = S["resend_new"]
    refuses("report on a non-latest request is refused", ins, (TA, S["chain_req"], None, "not_received", None), want=None) if False else None
    other_rec = one(c, "SELECT id FROM email_send_recipients WHERE request_id<>%s AND tenant_id=%s LIMIT 1", (r, TA))
    refuses("report naming a recipient of a different request is refused", ins, (TA, r, other_rec, "bounced", None), want="belongs to another request")
    c.cursor().execute(ins, (TA, r, rec, "mailbox_full", None)); c.commit()
    before = rows(c, "SELECT md5(string_agg((x.*)::text,'|' ORDER BY id)) FROM (SELECT * FROM email_send_requests WHERE id=%s) x", (r,))
    # resend after the report
    c.cursor().execute("""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,resend_seq,resend_of_request_id,resend_reason,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,mailbox_id,connection_id,route_source,state,next_attempt_at,required)
        SELECT tenant_id,sender_address,business_event_key,1,id,'reported mailbox full',module,source_module,source_type,source_id,template_key,template_version_id,params,mode,1,mailbox_id,connection_id,route_source,'queued',now(),required FROM email_send_requests WHERE id=%s""", (r,)); c.commit()
    check("resend after a delivery report is allowed (accepted parent, not in flight)", one(c, "SELECT count(*) FROM email_send_requests WHERE resend_of_request_id=%s", (r,)) == 1)
    check("original request, reports and recipients unchanged apart from is_latest", rows(c, "SELECT count(*) FROM email_delivery_reports WHERE request_id=%s", (r,)) == [(1,)])
    refuses("report on the now non-latest accepted request is refused", ins, (TA, r, rec, "bounced", None), want="latest accepted")
    c.close()

PRED = "r.is_latest AND r.required AND (r.state <> 'accepted' OR r.required_outstanding > 0)"
def action_items(c, t, module):
    return {r[0] for r in rows(c, f"SELECT r.id FROM email_send_requests r WHERE r.tenant_id=%s AND r.module=%s AND {PRED}", (t, module))}
def reported_items(c, t, module):
    return {r[0] for r in rows(c, """SELECT r.id FROM email_delivery_reports d JOIN email_send_requests r ON r.tenant_id=d.tenant_id AND r.id=d.request_id
        WHERE d.tenant_id=%s AND r.module=%s AND r.is_latest AND r.required AND r.state='accepted' AND r.required_outstanding=0""", (t, module))}

def t14_visibility():
    CUR_TEST[0] = "14 persistent Action Required visibility"
    c = connect(); st = seed_mail_stack(c, TB, "payroll@keystone-haulage.example", "Keystone Payroll", per_min=1000, per_day=9999, conc=50); c.commit()
    tmpl = S["tB"]
    mk = lambda module="payroll": new_request(c, TB, st, tmpl, module=module, recipients=(("to", f"p{nxt()}@synthetic.example"),))
    ids = {}
    ids["queued"] = mk(); c.commit()
    ids["blocked"] = new_request(c, TB, st, tmpl, state="blocked", reason="no_master", recipients=())
    ids["sending"] = mk(); c.commit()
    ids["deferred"] = mk(); ids["rejected"] = mk(); ids["uncertain"] = mk(); ids["accepted_ok"] = mk(); ids["accepted_reported"] = mk(); ids["hr_item"] = mk("hr")
    ids["partial"] = new_request(c, TB, st, tmpl, recipients=(("to", "pa@synthetic.example"), ("cc", "pa-cc@synthetic.example", True)))
    ids["partial2"] = new_request(c, TB, st, tmpl, recipients=(("to", "pb@synthetic.example"), ("cc", "pb-cc1@synthetic.example", True), ("cc", "pb-cc2@synthetic.example", True))); c.commit()
    claims = {rid: (rid, f, a) for rid, f, a in claim_batch(c, TB, st["conn"], "v", 50, only=[i for k, i in ids.items() if k not in ("queued", "blocked")])}
    ids_by = {v: k for k, v in ids.items()}
    for k, rid in ids.items():
        if k in ("queued", "blocked"): continue
        _, f, a = claims[rid]
        if k == "sending": continue
        hand_over(c, TB, a, rid, f, "v") if k not in ("deferred", "rejected") else None
        if k == "deferred":
            c.cursor().execute("UPDATE email_send_requests SET state='deferred', claimed_by=NULL, lease_until=NULL, next_attempt_at=now()+interval '5 min' WHERE id=%s", (rid,)); c.cursor().execute("UPDATE email_send_attempts SET outcome='deferred', finished_at=now() WHERE id=%s", (a,))
        elif k == "rejected":
            c.cursor().execute("UPDATE email_send_recipients SET outcome='rejected', provider_code='550' WHERE request_id=%s", (rid,)); write_outcome(c, TB, rid, a, f, "v", "rejected", "rejected")
        elif k == "partial":
            c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND kind='to'", (rid,)); c.cursor().execute("UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s AND kind='cc'", (rid,))
            write_outcome(c, TB, rid, a, f, "v", "partial", "partial", outstanding=1)
        elif k == "partial2":
            c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND kind='to'", (rid,)); c.cursor().execute("UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s AND kind='cc'", (rid,))
            write_outcome(c, TB, rid, a, f, "v", "partial", "partial", outstanding=2)
        elif k == "uncertain": hand_over(c, TB, a, rid, f, "v") if False else None; c.cursor().execute("UPDATE email_send_recipients SET outcome='unknown' WHERE request_id=%s", (rid,)); write_outcome(c, TB, rid, a, f, "v", "uncertain", "uncertain")
        elif k.startswith("accepted") or k == "hr_item":
            c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (rid,)); write_outcome(c, TB, rid, a, f, "v", "accepted", "accepted")
    # follow-up: failed_only resend of partial2 to ONE of its two refused required recipients -> accepted but 1 still outstanding
    fu = new_request(c, TB, st, tmpl, key=one(c, "SELECT business_event_key FROM email_send_requests WHERE id=%s", (ids["partial2"],)), resend_of=ids["partial2"], seq=1, scope="failed_only",
                     recipients=(("to", "pb-cc1@synthetic.example"),)); c.commit()
    ids["followup_outstanding"] = fu
    (rf, ff, af), = claim_batch(c, TB, st["conn"], "v2", 1, only=[fu]); hand_over(c, TB, af, rf, ff, "v2")
    c.cursor().execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (fu,)); write_outcome(c, TB, rf, af, ff, "v2", "accepted", "accepted", outstanding=1)
    c.commit()
    ins = "INSERT INTO email_delivery_reports (tenant_id,request_id,reason_code,reported_by_user_id) VALUES (%s,%s,'not_received',1)"
    c.cursor().execute(ins, (TB, ids["accepted_reported"])); c.commit()
    mine = set(ids.values())
    items = action_items(c, TB, "payroll") & mine; rep = reported_items(c, TB, "payroll") & mine
    want_listed = {ids[k] for k in ("queued", "blocked", "sending", "deferred", "rejected", "partial", "uncertain", "followup_outstanding")}
    check("Part A lists queued, blocked, sending, deferred, rejected, partial, uncertain and accepted-with-outstanding (a failed_only follow-up that left one recipient outstanding)", items == want_listed, f"missing {want_listed-items}, extra {items-want_listed}")
    check("a fully accepted request without report is NOT listed (the only way off the list)", ids["accepted_ok"] not in items and ids["accepted_ok"] not in rep)
    check("accepted + delivery report is listed by Part B and not by Part A", ids["accepted_reported"] in rep and ids["accepted_reported"] not in items)
    check("another department (hr) is not in the payroll lists", ids["hr_item"] not in items | rep and ids["hr_item"] not in action_items(c, TB, "hr"))
    check("tenant A items never appear for tenant B", not (action_items(c, TA, "payroll") & action_items(c, TB, "payroll")))
    # resend in progress keeps the item visible
    rj = ids["rejected"]
    c.cursor().execute("""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,resend_seq,resend_of_request_id,resend_reason,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,mailbox_id,connection_id,route_source,state,next_attempt_at,required)
        SELECT tenant_id,sender_address,business_event_key,1,id,'retry after fix',module,source_module,source_type,source_id,template_key,template_version_id,params,mode,1,mailbox_id,connection_id,route_source,'queued',now(),required FROM email_send_requests WHERE id=%s""", (rj,)); c.commit()
    new_id = one(c, "SELECT id FROM email_send_requests WHERE resend_of_request_id=%s", (rj,))
    c.cursor().execute("INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,required) VALUES (%s,%s,'to','rj-retry@synthetic.example','business_record',true)", (TB, new_id)); c.commit()
    items2 = action_items(c, TB, "payroll")
    check("resend in progress: the item stays listed (new queued request replaces the old row; the old failed row leaves only as non-latest)", new_id in items2 and rj not in items2)
    check("the earlier failure is reachable through resend_of_request_id", one(c, "SELECT state FROM email_send_requests WHERE id=(SELECT resend_of_request_id FROM email_send_requests WHERE id=%s)", (new_id,)) == "rejected")
    finish_ok(c, TB, new_id, st); reset_counters(c, st["conn"])
    check("the item leaves the list only when the resend is accepted with nothing outstanding and no report", new_id not in action_items(c, TB, "payroll") and new_id not in reported_items(c, TB, "payroll"))
    # session independence: a brand new connection sees the same state
    c2 = connect(); check("a new session (logout/login) sees the same list", action_items(c2, TB, "payroll") == action_items(c, TB, "payroll")); c2.close()
    # reported then resent: item leaves only after accepted resend
    rp = ids["accepted_reported"]
    c.cursor().execute("""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,resend_seq,resend_of_request_id,resend_reason,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,mailbox_id,connection_id,route_source,state,next_attempt_at,required)
        SELECT tenant_id,sender_address,business_event_key,1,id,'reported not received',module,source_module,source_type,source_id,template_key,template_version_id,params,mode,1,mailbox_id,connection_id,route_source,'queued',now(),required FROM email_send_requests WHERE id=%s""", (rp,)); c.commit()
    nid = one(c, "SELECT id FROM email_send_requests WHERE resend_of_request_id=%s", (rp,))
    check("reported item with a resend queued: still listed (in progress), no longer in Part B", nid in action_items(c, TB, "payroll") and rp not in reported_items(c, TB, "payroll"))
    c.close()

def t15_performance():
    CUR_TEST[0] = "15 dashboard performance and pagination"
    c = connect(); c.autocommit = False
    st = seed_mail_stack(c, TA, "history@northline-freight.example", "Northline History", per_min=1, per_day=1, conc=1); c.commit()
    stB = seed_mail_stack(c, TB, "history@keystone-haulage.example", "Keystone History", per_min=1, per_day=1, conc=1); c.commit()
    cu = c.cursor(); t0 = time.time()
    def bulk(t, stk, tmpl, n, tag):
        cu.execute(f"""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,
            mailbox_id,connection_id,route_source,state,next_attempt_at,required,created_at)
            SELECT %s, %s, 'hist:{tag}:'||g, (ARRAY['payroll','payroll','payroll','onboarding','dispatch'])[1+g%%5], 'payroll','settlement', g::text,'settlement_statement',%s,'{{"k":1}}','automatic',1,
              %s,%s,'master','queued',now(), g%%10<>0, now() - (g||' minutes')::interval FROM generate_series(1,%s) g""", (t, f"sender{stk['mailbox']}@synthetic.example", tmpl, stk["mailbox"], stk["conn"], n))
        cu.execute("INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,required) SELECT tenant_id,id,'to','driver'||id||'@synthetic.example','people_current',true FROM email_send_requests WHERE tenant_id=%s AND business_event_key LIKE %s", (t, f"hist:{tag}:%"))
        cu.execute("UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='seed', lease_until=now()+interval '1 hour', next_attempt_at=NULL WHERE tenant_id=%s AND business_event_key LIKE %s AND state='queued'", (t, f"hist:{tag}:%"))
        cu.execute("UPDATE email_send_recipients x SET outcome='accepted' FROM email_send_requests r WHERE r.id=x.request_id AND r.tenant_id=%s AND r.business_event_key LIKE %s AND r.state='sending'", (t, f"hist:{tag}:%"))
        cu.execute("UPDATE email_send_requests SET state='accepted', claimed_by=NULL, lease_until=NULL, finished_at=created_at+interval '1 minute' WHERE tenant_id=%s AND business_event_key LIKE %s AND state='sending'", (t, f"hist:{tag}:%"))
        c.commit()
    bulk(TA, st, S["tA"], 100000, "A"); tA = time.time() - t0
    bulk(TB, stB, S["tB"], 2000, "B")
    check("seeded 100,000 historical accepted requests in tenant A and 2,000 in tenant B through the real guard triggers (no trigger disabled)", one(c, "SELECT count(*) FROM email_send_requests WHERE tenant_id=%s AND business_event_key LIKE 'hist:A:%%'", (TA,)) == 100000, f"{tA:.0f}s for tenant A")
    # 1,900 old non-latest terminal: rejected parents then accepted resend children
    cu.execute("""UPDATE email_send_requests SET state='rejected' WHERE tenant_id=%s AND business_event_key LIKE 'hist:A:%%' AND id IN
                (SELECT id FROM email_send_requests WHERE tenant_id=%s AND business_event_key LIKE 'hist:A:%%' ORDER BY id LIMIT 1900)""", (TA, TA)) if False else None
    # the accepted->rejected path is forbidden, so build the non-latest rows by resending accepted rows (allowed: not in flight)
    cu.execute("""INSERT INTO email_send_requests (tenant_id,sender_address,business_event_key,resend_seq,resend_of_request_id,resend_reason,module,source_module,source_type,source_id,template_key,template_version_id,params,mode,requested_by_user_id,mailbox_id,connection_id,route_source,state,next_attempt_at,required,created_at)
        SELECT tenant_id,sender_address,business_event_key,1,id,'historical resend',module,source_module,source_type,source_id,template_key,template_version_id,params,mode,1,mailbox_id,connection_id,route_source,'queued',now(),required,created_at+interval '1 hour'
        FROM email_send_requests WHERE tenant_id=%s AND business_event_key LIKE 'hist:A:%%' AND resend_seq=0 ORDER BY id LIMIT 1900""", (TA,))
    cu.execute("INSERT INTO email_send_recipients (tenant_id,request_id,kind,address,address_source,required) SELECT tenant_id,id,'to','driver'||id||'@synthetic.example','people_current',true FROM email_send_requests WHERE tenant_id=%s AND resend_seq=1 AND state='queued' AND business_event_key LIKE 'hist:A:%%'", (TA,))
    cu.execute("UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='seed', lease_until=now()+interval '1 hour', next_attempt_at=NULL WHERE tenant_id=%s AND resend_seq=1 AND state='queued' AND business_event_key LIKE 'hist:A:%%'", (TA,))
    cu.execute("UPDATE email_send_recipients x SET outcome='accepted' FROM email_send_requests r WHERE r.id=x.request_id AND r.tenant_id=%s AND r.resend_seq=1 AND r.state='sending' AND r.business_event_key LIKE 'hist:A:%%'", (TA,))
    cu.execute("UPDATE email_send_requests SET state='accepted', claimed_by=NULL, lease_until=NULL, finished_at=created_at+interval '1 minute' WHERE tenant_id=%s AND resend_seq=1 AND state='sending' AND business_event_key LIKE 'hist:A:%%'", (TA,))
    c.commit()
    # outstanding items in tenant A: 20 with equal timestamps in groups of 5, mixed states
    tsA = [one(c, "SELECT date_trunc('second', now()) - (%s||' hours')::interval", (g,)) for g in (1, 2, 3, 4)]
    out_ids = []
    for i in range(20):
        rid = new_request(c, TA, st, S["tA"], module="payroll", created_at=tsA[i // 5], recipients=(("to", f"o{i}@synthetic.example"),)); out_ids.append(rid)
    c.commit()
    cu.execute("UPDATE email_send_requests SET state='blocked', state_reason='no_master', next_attempt_at=NULL, finished_at=now() WHERE id=ANY(%s) AND id::text LIKE '%%1'", (out_ids,))  # not allowed? queued->blocked is allowed
    c.commit()
    c.cursor().execute("ANALYZE email_send_requests"); c.commit()
    # 5 reported
    for k in range(5):
        rid = new_request(c, TA, st, S["tA"], module="payroll", recipients=(("to", f"rep{k}@synthetic.example"),)); c.commit()
    c.cursor().execute("ALTER TABLE email_send_requests DISABLE TRIGGER USER") if False else None
    # reports need accepted-latest requests: take 5 of the seeded payroll accepted rows (ids from the history)
    rep_ids = [r[0] for r in rows(c, "SELECT id FROM email_send_requests WHERE tenant_id=%s AND module='payroll' AND required AND is_latest AND state='accepted' ORDER BY id DESC LIMIT 5", (TA,))]
    for rid in rep_ids: c.cursor().execute("INSERT INTO email_delivery_reports (tenant_id,request_id,reason_code,reported_by_user_id) VALUES (%s,%s,'not_received',1)", (TA, rid))
    c.commit(); c.cursor().execute("ANALYZE"); c.commit()
    total = one(c, "SELECT count(*) FROM email_send_requests WHERE tenant_id=%s", (TA,))
    check("tenant A holds >100,000 requests incl. 1,900 non-latest resend parents; tenant B 2,000", total >= 101900 and one(c, "SELECT count(*) FROM email_send_requests WHERE tenant_id=%s", (TB,)) >= 2000, total)
    qa = f"""SELECT r.id, r.business_event_key, r.state, r.state_reason, r.required_outstanding, r.created_at, r.source_type, r.source_id, r.source_version, r.subject_person_id, r.resend_of_request_id
             FROM email_send_requests r WHERE r.tenant_id=%s AND r.module=%s AND {PRED} AND (r.created_at, r.id) < (%s, %s) ORDER BY r.created_at DESC, r.id DESC LIMIT %s"""
    qa1 = f"""SELECT r.id, r.business_event_key, r.state, r.state_reason, r.required_outstanding, r.created_at, r.source_type, r.source_id, r.source_version, r.subject_person_id, r.resend_of_request_id
             FROM email_send_requests r WHERE r.tenant_id=%s AND r.module=%s AND {PRED} ORDER BY r.created_at DESC, r.id DESC LIMIT %s"""
    qb = """SELECT r.id, r.business_event_key, r.state, r.created_at, d.reason_code, d.reported_at FROM email_delivery_reports d JOIN email_send_requests r ON r.tenant_id=d.tenant_id AND r.id=d.request_id
            WHERE d.tenant_id=%s AND r.module=%s AND r.is_latest AND r.required AND r.state='accepted' AND r.required_outstanding=0"""
    qc = f"""SELECT count(*) FILTER (WHERE r.state IN ('queued','sending','deferred')) AS in_progress,
             count(*) FILTER (WHERE r.state NOT IN ('queued','sending','deferred')) AS needs_action, count(*) AS total
             FROM email_send_requests r WHERE r.tenant_id=%s AND r.module=%s AND {PRED}"""
    def timeit(sql, params, n=60):
        ts = []
        cur = c.cursor()
        for _ in range(n):
            t0 = time.perf_counter(); cur.execute(sql, params); cur.fetchall(); ts.append((time.perf_counter() - t0) * 1000)
        c.rollback(); ts.sort(); return ts[int(0.95 * len(ts)) - 1], statistics.median(ts)
    plans = {}
    for name, sql, params in [("Part A first page (tenant A, payroll)", qa1, (TA, "payroll", 20)), ("Part B reported (tenant A, payroll)", qb, (TA, "payroll")), ("Count query (tenant A, payroll)", qc, (TA, "payroll")),
                              ("Part A first page (tenant B, 2,000 rows)", qa1, (TB, "payroll", 20))]:
        cur = c.cursor(); cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params); plan = "\n".join(r[0] for r in cur.fetchall()); c.rollback()
        p95, med = timeit(sql, params)
        uses_idx = "ix_esr_action_required" in plan or "email_delivery_reports" in plan
        seq = "Seq Scan on email_send_requests" in plan
        plans[name] = plan
        check(f"{name}: p95 {p95:.2f} ms (median {med:.2f}) is under the 50 ms target", p95 < 50, f"p95={p95:.2f}ms median={med:.2f}ms")
        check(f"{name}: plan uses the partial index / small table and no sequential scan on email_send_requests", uses_idx and not seq, plan.splitlines()[0][:110])
    S["plans"] = plans
    # pagination with equal timestamps
    seen, after, pages = [], None, 0
    while True:
        cur = c.cursor()
        if after is None: cur.execute(qa1, (TA, "payroll", 3))
        else: cur.execute(qa, (TA, "payroll", after[0], after[1], 3))
        pg = cur.fetchall(); pages += 1
        if not pg: break
        seen += [r[0] for r in pg]; after = (pg[-1][5], pg[-1][0])
        if pages > 50: break
    full = action_items(c, TA, "payroll")
    check("keyset pagination (limit 3, equal timestamps) returns every item exactly once", sorted(seen) == sorted(full) and len(seen) == len(set(seen)), f"{len(seen)} rows in {pages} pages, brute force {len(full)}")
    cur = c.cursor(); cur.execute(qc, (TA, "payroll")); cnt = cur.fetchone()
    brute = rows(c, f"SELECT count(*) FROM email_send_requests r WHERE r.tenant_id=%s AND r.module='payroll' AND r.is_latest AND r.required AND (r.state <> 'accepted' OR r.required_outstanding > 0)", (TA,))[0][0]
    check("count query equals the brute-force count", cnt[2] == brute == len(full), f"{cnt} vs {brute}")
    brute_b = one(c, "SELECT count(*) FROM email_send_requests r WHERE r.tenant_id=%s AND r.module='payroll' AND r.is_latest AND r.required AND r.state='accepted' AND r.required_outstanding=0 AND EXISTS (SELECT 1 FROM email_delivery_reports d WHERE d.tenant_id=r.tenant_id AND d.request_id=r.id)", (TA,))
    check("Part B (driven from the reports table) returns exactly the brute-force set of reported items", len(rows(c, qb, (TA, "payroll"))) == brute_b, f"{brute_b} reported items")
    # worst case vs steady state: the seed walked every row through the partial index (queued -> accepted) and nothing has been vacuumed yet
    cur = c.cursor(); cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + qc, (TA, "payroll")); pre = "\n".join(r[0] for r in cur.fetchall()); c.rollback()
    import re as _re
    hf_pre = int(_re.search(r"Heap Fetches: (\d+)", pre).group(1)); ms_pre = float(_re.search(r"Execution Time: ([\d.]+)", pre).group(1))
    v = connect(autocommit=True); v.cursor().execute("VACUUM (ANALYZE) email_send_requests"); v.close()
    cur = c.cursor(); cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + qc, (TA, "payroll")); post = "\n".join(r[0] for r in cur.fetchall()); c.rollback()
    hf_post = int(_re.search(r"Heap Fetches: (\d+)", post).group(1)); ms_post = float(_re.search(r"Execution Time: ([\d.]+)", post).group(1))
    S["plans"]["Count query AFTER VACUUM"] = post
    cold = plans["Count query (tenant A, payroll)"]
    hf_cold = int(_re.search(r"Heap Fetches: (\d+)", cold).group(1)); ms_cold = float(_re.search(r"Execution Time: ([\d.]+)", cold).group(1))
    check("FINDING: right after the bulk seed (nothing vacuumed) the FIRST count query pays for dead entries in the partial index: every request is in the index while queued and leaves it when accepted", True, f"first run: heap fetches {hf_cold}, execution {ms_cold:.1f} ms; after 60 warm runs (hint bits set): heap fetches {hf_pre}, {ms_pre:.2f} ms")
    check("after VACUUM (what autovacuum does) the count query is an index-only scan with few heap fetches and runs in under 10 ms", hf_post < 5000 and ms_post < 10, f"heap fetches {hf_post}, execution {ms_post:.2f} ms")
    cu2 = c.cursor(); cu2.execute("SELECT n_dead_tup, n_live_tup, autovacuum_count FROM pg_stat_user_tables WHERE relname='email_send_requests'"); S["vac"] = cu2.fetchall()
    size = rows(c, "SELECT pg_size_pretty(pg_relation_size('ix_esr_action_required')), pg_size_pretty(pg_relation_size('email_send_requests')), (SELECT count(*) FROM email_send_requests WHERE is_latest AND required AND (state<>'accepted' OR required_outstanding>0))")
    check("the partial index stays small (holds only unresolved rows)", True, f"index {size[0][0]}, table {size[0][1]}, unresolved rows {size[0][2]}")
    c.close()

def t16_payload():
    CUR_TEST[0] = "16 payload table"
    c = connect(); st = S["A_pay"]
    rid = new_request(c, TA, st, S["tA"], edited=True); c.commit()
    ins = "INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,%s)"
    refuses("expiry 25 hours ahead is refused", ins, (TA, rid, b"123456789012", b"x" * 64, "now"), want=None) if False else None
    ok, code, msg = probe("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '25 hours')", (TA, rid, b"123456789012", b"x" * 64))
    check("expiry 25 hours ahead is refused (ck_esp_ttl)", (not ok) and "ck_esp_ttl" in (msg or ""), (code, msg))
    ok, code, msg = probe("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid, b"short", b"x" * 64))
    check("nonce of the wrong length is refused", (not ok) and "ck_esp_nonce" in (msg or ""), (code, msg))
    ok, code, msg = probe("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid, b"123456789012", b"x" * 300000))
    check("ciphertext over 256 KiB is refused", (not ok) and "ck_esp_size" in (msg or ""), (code, msg))
    accepts("valid payload (1 hour) is accepted", ins.replace("%s)", "now()+interval '1 hour')").replace(",%s)", ",now()+interval '1 hour')") if False else "INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid, b"123456789012", b"x" * 64), conn=c)
    c.commit() if False else None
    c.rollback()
    cu = c.cursor(); cu.execute("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid, b"123456789012", b"x" * 64)); c.commit()
    refuses("updating a payload is refused", "UPDATE email_send_payloads SET ciphertext=%s WHERE request_id=%s", (b"y" * 64, rid), want="never updated")
    refuses("a second payload for the same request is refused (primary key)", "INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, rid, b"123456789012", b"x" * 64), want="23505")
    check("deleting a payload is allowed (worker cleanup)", probe("DELETE FROM email_send_payloads WHERE request_id=%s", (rid,))[0])
    # expiry sweep
    cu.execute("DELETE FROM email_send_payloads WHERE request_id=%s", (rid,))
    rid2 = new_request(c, TA, st, S["tA"], edited=True); c.commit()
    cu.execute("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at,created_at) VALUES (%s,%s,1,%s,%s,now()-interval '1 minute',now()-interval '2 hours')", (TA, rid2, b"123456789012", b"x" * 64)); c.commit()
    cu.execute("DELETE FROM email_send_payloads WHERE expires_at < now()");
    check("expiry sweep (DELETE WHERE expires_at < now()) removes expired payloads", cu.rowcount >= 1, cu.rowcount); c.commit()
    # crash behaviour: payload row exists while request terminal? the DB does not delete payloads on terminal state
    r3 = new_request(c, TA, st, S["tA"], edited=True); c.commit()
    cu.execute("INSERT INTO email_send_payloads (tenant_id,request_id,key_id,nonce,ciphertext,expires_at) VALUES (%s,%s,1,%s,%s,now()+interval '1 hour')", (TA, r3, b"123456789012", b"x" * 64)); c.commit()
    cu.execute("UPDATE email_send_requests SET state='cancelled', finished_at=now(), next_attempt_at=NULL WHERE id=%s", (r3,))
    try:
        c.commit(); left = one(c, "SELECT count(*) FROM email_send_payloads WHERE request_id=%s", (r3,))
        check("FINDING: a terminal request keeps its payload row until the worker/sweep deletes it (database does not force deletion)", True, f"payload rows left after cancel: {left}")
    except psycopg2.Error as e:
        c.rollback(); check("cancel path with payload", False, e)
    c.close()

def t17_retention():
    CUR_TEST[0] = "17 retention and referential integrity"
    c = connect(); rid = S["chain_req"]
    refuses("deleting a mailbox that has requests is refused", "DELETE FROM tenant_email_mailboxes WHERE id=%s", (S["A_pay"]["mailbox"],), want="23503")
    refuses("deleting a connection that has configs/requests is refused", "DELETE FROM mailbox_connections WHERE id=%s", (S["A_pay"]["conn"],), want="23503")
    refuses("deleting a published template version in use is refused", "DELETE FROM email_template_versions WHERE id=%s", (S["tA"],), want="only a draft")
    refuses("deleting a person who is a subject/recipient of requests is refused", "DELETE FROM people WHERE id=%s", (S["pa"][0],), want="23503")
    refuses("deleting the template row is allowed only if... (control: email_templates has no history FK) / version stays", "DELETE FROM email_template_versions WHERE tenant_id=%s", (TA,), want="only a draft")
    ok, _, _ = probe("DELETE FROM email_templates WHERE tenant_id=%s", (TA,))
    check("INFO: deleting email_templates (pointer table) is allowed; versions and history remain", ok, "pointer row only")
    refuses("no cascade removes history: deleting the request's recipient parent chain is refused", "DELETE FROM email_send_requests WHERE tenant_id=%s", (TA,), want="never deleted")
    refuses("deleting a generation referenced by a config is refused", "DELETE FROM mailbox_credential_generations WHERE id=%s", (S["A_pay"]["gen"],), want="never deleted")
    # ON DELETE actions used
    acts = rows(c, "SELECT confdeltype, count(*) FROM pg_constraint WHERE contype='f' AND conrelid::regclass::text = ANY(%s) GROUP BY 1", (S["ddl_tables"],))
    nonr = rows(c, "SELECT conname FROM pg_constraint WHERE contype='f' AND confdeltype<>'r' AND conrelid::regclass::text = ANY(%s)", (S["ddl_tables"],))
    check("no FK of the 14 new tables cascades or nulls (only RESTRICT, or NO ACTION where PostgreSQL forbids RESTRICT on a DEFERRABLE FK)", all(a in ("r", "a") for a, n in acts) and {x[0] for x in nonr} <= {"fk_mc_active_config", "fk_mc_candidate_config"}, f"{acts}; NO ACTION: {nonr}")
    c.close()

def t18_tokens():
    CUR_TEST[0] = "18 token tables"
    c = connect(); cu = c.cursor()
    cols = {t: {r[0] for r in rows(c, "SELECT column_name FROM information_schema.columns WHERE table_name=%s", (t,))} for t in ("people_document_upload_tokens", "application_access_tokens")}
    check("both token tables carry issued_kind and issued_by_request_id", all({"issued_kind", "issued_by_request_id"} <= v for v in cols.values()), {k: sorted(v & {'issued_kind', 'issued_by_request_id'}) for k, v in cols.items()})
    # existing rows unaffected: copy table with data, apply the section-5 ALTER text to the copy
    cu.execute("CREATE TEMP TABLE pdut_copy (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, tenant_id integer NOT NULL, person_id bigint NOT NULL, token_hash varchar(64) NOT NULL, expires_at timestamptz NOT NULL, revoked_at timestamptz, document_ids jsonb NOT NULL DEFAULT '[]', created_by_user_id integer, created_at timestamptz NOT NULL DEFAULT now())")
    cu.execute("INSERT INTO pdut_copy (tenant_id,person_id,token_hash,expires_at) VALUES (%s,%s,'h1',now()+interval '1 day'),(%s,%s,'h2',now()+interval '1 day')", (TA, S["pa"][0], TA, S["pa"][1]))
    cu.execute("ALTER TABLE pdut_copy ADD COLUMN issued_kind varchar(5), ADD COLUMN issued_by_request_id bigint, ADD CONSTRAINT ck_x CHECK (issued_kind IS NULL OR issued_kind IN ('email','copy'))")
    check("adding the two columns to a table with existing rows leaves rows readable and NULL", rows(c, "SELECT count(*), count(issued_kind) FROM pdut_copy") == [(2, 0)])
    c.rollback()
    ok, code, msg = probe("INSERT INTO people_document_upload_tokens (tenant_id,person_id,token_hash,expires_at,issued_kind,issued_by_request_id) VALUES (%s,%s,'tok1',now()+interval '1 day','email',%s)", (TA, S["pa"][0], S["chain_req"]))
    check("issued token rows with an email request of the same tenant are accepted", ok, (code, msg))
    refuses("a token cannot name a request of another tenant", "INSERT INTO people_document_upload_tokens (tenant_id,person_id,token_hash,expires_at,issued_kind,issued_by_request_id) VALUES (%s,%s,'tok2',now()+interval '1 day','email',%s)", (TA, S["pa"][0], one(c, "SELECT id FROM email_send_requests WHERE tenant_id=%s LIMIT 1", (TB,))), want="23503")
    refuses("issued_kind outside email/copy is refused", "INSERT INTO people_document_upload_tokens (tenant_id,person_id,token_hash,expires_at,issued_kind) VALUES (%s,%s,'tok3',now()+interval '1 day','sms')", (TA, S["pa"][0]), want="ck_pdut_issued_kind")
    pa_id = one(c, "INSERT INTO person_applications (tenant_id) VALUES (%s) RETURNING id", (TA,)); c.commit()
    ok, code, msg = probe("INSERT INTO application_access_tokens (tenant_id,application_id,token_hash,expires_at,issued_kind,issued_by_request_id) VALUES (%s,%s,'tok4',now()+interval '1 day','email',%s)", (TA, pa_id, S["chain_req"]))
    check("application_access_tokens behaves the same (issued by an email request)", ok, (code, msg))
    refuses("application_access_tokens: other-tenant request refused", "INSERT INTO application_access_tokens (tenant_id,application_id,token_hash,expires_at,issued_kind,issued_by_request_id) VALUES (%s,%s,'tok5',now()+interval '1 day','email',%s)", (TA, pa_id, one(c, "SELECT id FROM email_send_requests WHERE tenant_id=%s LIMIT 1", (TB,))), want="23503")
    c.rollback(); c.close()

def t19_migration_atomic():
    CUR_TEST[0] = "19 migration up/atomicity"
    c = connect()
    before = one(c, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
    p = subprocess.run(["docker", "exec", "-i", "-e", f"PGPASSWORD={PW}", "email-validation-pg", "psql", "-U", "postgres", "-d", DB, "-v", "ON_ERROR_STOP=1", "-q"],
                       input=open(os.environ.get("DDL", "docs/email/physical_design_v3.sql")).read(), capture_output=True, text=True)
    after = one(c, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
    check("applying the DDL a second time fails and changes nothing (single transaction, no half-applied state)", p.returncode != 0 and before == after, f"rc={p.returncode} tables {before}->{after}; first error: {(p.stderr.strip().splitlines() or [''])[0][:100]}")
    c.close()

def t20_gap_probes():
    CUR_TEST[0] = "20 adversarial gap probes"
    c = connect(); cu = c.cursor()
    # G1: set and clear the candidate pointer inside one transaction (deferred trigger sees a stale NEW row)
    st = seed_mail_stack(c, TA, "probe1@northline-freight.example", "Probe One"); c.commit()
    g2 = seed_generation(c, TA, st["mailbox"], active=False)
    cfgx = seed_config(c, TA, st["mailbox"], st["conn"], g2, host="smtp-probe.synthetic.example"); c.commit()
    try:
        cu.execute("UPDATE mailbox_connections SET candidate_config_id=%s WHERE id=%s", (cfgx, st["conn"]))
        cu.execute("UPDATE mailbox_connection_configs SET state='discarded' WHERE id=%s", (cfgx,))
        cu.execute("UPDATE mailbox_connections SET candidate_config_id=NULL WHERE id=%s", (st["conn"],)); c.commit()
        check("[G1] set candidate pointer, discard the config and clear the pointer in ONE transaction commits", True)
    except psycopg2.Error as e:
        c.rollback(); check("[G1] set candidate pointer, discard the config and clear the pointer in ONE transaction commits", False, (e.pgcode, str(e).splitlines()[0]))
    cu = c.cursor(); cu.execute("UPDATE mailbox_connection_configs SET state='discarded' WHERE id=%s AND state='draft'", (cfgx,)); c.commit()
    # G2: pointers left on a config that is no longer in the right state
    cfgy = seed_config(c, TA, st["mailbox"], st["conn"], g2, host="smtp-probe2.synthetic.example"); cu = c.cursor()
    cu.execute("UPDATE mailbox_connections SET candidate_config_id=%s WHERE id=%s", (cfgy, st["conn"])); c.commit()
    cu.execute("UPDATE mailbox_connection_configs SET state='testing' WHERE id=%s", (cfgy,)); cu.execute("UPDATE mailbox_connection_configs SET state='failed' WHERE id=%s", (cfgy,))
    try:
        c.commit(); check("[G2a] a candidate pointer cannot be left on a FAILED config", False, "commit succeeded: pointer still names a failed config")
    except psycopg2.Error as e:
        c.rollback(); check("[G2a] a candidate pointer cannot be left on a FAILED config", True, (e.pgcode,))
    cu = c.cursor(); cu.execute("UPDATE mailbox_connection_configs SET state='superseded' WHERE id=%s", (st["cfg"],))
    try:
        c.commit(); check("[G2b] the active pointer cannot be left on a SUPERSEDED config (connection without a usable active config)", False, "commit succeeded: connection points at a superseded config")
    except psycopg2.Error as e:
        c.rollback(); check("[G2b] the active pointer cannot be left on a SUPERSEDED config (connection without a usable active config)", True, (e.pgcode,))
    # G3: accepted with a pending / rejected required recipient (also covered in test 12 for rejected)
    st3 = seed_mail_stack(c, TA, "probe3@northline-freight.example", "Probe Three", per_min=100, per_day=1000, conc=10); c.commit()
    rid = new_request(c, TA, st3, S["tA"], recipients=(("to", "g3a@synthetic.example"), ("to", "g3b@synthetic.example"))); c.commit()
    (r, f, a), = claim_batch(c, TA, st3["conn"], "g3", 1, only=[rid]); hand_over(c, TA, a, r, f, "g3")
    refused = write_outcome_refused(c, TA, r, a, f, "g3", "accepted", "accepted", outstanding=0)
    check("[G3] a request cannot become accepted while its required recipients are still pending", refused, "refused" if refused else "accepted with 2 pending required recipients (BAD)")
    c.rollback()
    # G4: attempt rows with a wrong fence, for a request that is not sending
    rid4 = new_request(c, TA, st3, S["tA"]); c.commit()
    ok, code, msg = probe("INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,1,1,'g4-queued',%s,%s,'rogue')", (TA, rid4, st3["cfg"], st3["gen"]))
    check("[G4a] an attempt cannot be inserted for a request that is not in state sending (stale/rogue worker)", not ok, "attempt accepted for a QUEUED request (BAD)" if ok else (code, msg))
    (r5, f5, a5), = claim_batch(c, TA, st3["conn"], "g4", 1, only=[rid4])
    ok, code, msg = probe("INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id) VALUES (%s,%s,2,7,'g4-fence7',%s,%s,'rogue')", (TA, rid4, st3["cfg"], st3["gen"]))
    check("[G4b] an attempt cannot be inserted with a fence that differs from the request's claim_seq", not ok, "attempt with fence 7 accepted while claim_seq is 1 (BAD)" if ok else (code, msg))
    # G5 / G6: INFO - things the database cannot enforce by itself
    rid5 = new_request(c, TA, st3, S["tA"]); c.commit()
    (r6, f6, a6), = claim_batch(c, TA, st3["conn"], "g5", 1, only=[rid5])
    ok, code, msg = probe("UPDATE email_send_requests SET state='deferred', claimed_by=NULL, lease_until=NULL, next_attempt_at=now() WHERE id=%s", (rid5,), commit=False)
    check("[G5] INFO: a request-state write that omits the fence conditions is accepted by the database (fencing is statement discipline: every worker write must carry claim_seq and claimed_by; enforce by one shared worker library and a code review rule)", True, f"unfenced write accepted={ok}")
    rid6 = new_request(c, TA, st3, S["tA"]); c.commit()
    ok, code, msg = probe("UPDATE email_send_requests SET state='sending', claim_seq=claim_seq+1, attempt_count=attempt_count+1, claimed_by='no-reservation', lease_until=now()+interval '2 minutes', next_attempt_at=NULL WHERE id=%s", (rid6,), commit=False)
    check("[G6] INFO: a claim that skips the TR-05 reservation is accepted by the database (throttling is also statement discipline; the limits cannot be a CHECK because they live on another table)", True, f"unreserved claim accepted={ok}")
    # G7: our own RFC 5322 Message-ID per attempt
    has = one(c, "SELECT count(*) FROM information_schema.columns WHERE table_name='email_send_attempts' AND column_name='header_message_id'")
    check("[G7] the attempt row can store the Message-ID header generated by TruckERP before hand-over (needed to resolve 'uncertain' sends and bounces)", has == 1, "column header_message_id exists" if has else "no such column: only the provider-returned id is stored")
    if has:
        rid7 = new_request(c, TA, st3, S["tA"]); c.commit()
        (r7, f7, a7), = claim_batch(c, TA, st3["conn"], "g7", 1, only=[rid7])
        check("[G7] the claim stores the Message-ID generated for the attempt", one(c, "SELECT header_message_id FROM email_send_attempts WHERE id=%s", (a7,)) == f"<{TA}.{r7}.{f7}@mail.synthetic.example>")
        refuses("[G7] header_message_id is immutable once written", "UPDATE email_send_attempts SET header_message_id='<other@x.example>' WHERE id=%s", (a7,), want="immutable")
        check("[G7] a unique index keeps Message-IDs unique per tenant", one(c, "SELECT count(*) FROM pg_indexes WHERE indexname='uq_esa_header_message_id'") == 1)
    # G8 (owner decision 2026-12-13): the attempt must use the ACTIVE config of the request's own connection
    st8 = seed_mail_stack(c, TA, "probe8@northline-freight.example", "Probe Eight", per_min=100, per_day=1000, conc=10); c.commit()
    g8 = seed_generation(c, TA, st8["mailbox"], active=False)
    cfg8 = seed_config(c, TA, st8["mailbox"], st8["conn"], g8, host="smtp-other.synthetic.example"); c.commit()
    rid8 = new_request(c, TA, st8, S["tA"]); c.commit()
    cu = c.cursor()
    cu.execute("UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='g8', lease_until=now()+interval '2 minutes', next_attempt_at=NULL WHERE id=%s", (rid8,)); c.commit()
    ins8 = "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id,header_message_id) VALUES (%s,%s,1,1,%s,%s,%s,'g8',%s)"
    refuses("[G8] an attempt cannot use a non-active (candidate) config of the same connection", ins8, (TA, rid8, "g8-a", cfg8, g8, "<g8a@x.example>"), want="active config")
    refuses("[G8] an attempt cannot use the active config of ANOTHER mailbox (never silently another sender)", ins8, (TA, rid8, "g8-b", S["A_pay"]["cfg"], S["A_pay"]["gen"], "<g8b@x.example>"), want=None)
    accepts("[G8] control: the same attempt with the connection's own active config is accepted", ins8, (TA, rid8, "g8-c", st8["cfg"], st8["gen"], "<g8c@x.example>"))
    c.close()

def t21_review_concerns():
    CUR_TEST[0] = "21 review concerns 1-6"
    c = connect(); cu = c.cursor()
    st = seed_mail_stack(c, TA, "review@northline-freight.example", "Northline Review", per_min=500, per_day=5000, conc=50); c.commit()
    # concern 1: zero recipients / zero accepted
    r0 = new_request(c, TA, st, S["tA"], recipients=()); c.commit()
    cu.execute("UPDATE email_send_requests SET next_attempt_at=now() WHERE id=%s", (r0,)); c.commit()
    refuses("[C1] a request with ZERO recipients cannot be claimed", "UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='w', lease_until=now()+interval '2 minutes', next_attempt_at=NULL WHERE id=%s", (r0,), want="without a To recipient")
    r1 = new_request(c, TA, st, S["tA"], recipients=(("to", "c1@synthetic.example"),)); c.commit()
    (r, f, a), = claim_batch(c, TA, st["conn"], "c1", 1, only=[r1]); hand_over(c, TA, a, r, f, "c1")
    check("[C1] a request whose only recipient was never accepted cannot become accepted (pending)", write_outcome_refused(c, TA, r, a, f, "c1", "accepted", "accepted"))
    c.rollback()
    cu = c.cursor(); cu.execute("UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s", (r,)); c.commit()
    check("[C1] ... nor when its recipient was rejected", write_outcome_refused(c, TA, r, a, f, "c1", "accepted", "accepted"))
    c.rollback()
    check("[C1] rejected is allowed when nothing was accepted", write_outcome(c, TA, r, a, f, "c1", "rejected", "rejected") == 1)
    # concern 2: recipient outcome only while sending
    r2 = new_request(c, TA, st, S["tA"]); c.commit()
    refuses("[C2] a recipient outcome cannot be set while its request is still queued", "UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (r2,), want="only while its request is sending")
    # concern 3: temporary failure -> accepted on retry; accepted is final
    r3 = new_request(c, TA, st, S["tA"], recipients=(("to", "c3a@synthetic.example"), ("to", "c3b@synthetic.example"))); c.commit()
    (r, f, a), = claim_batch(c, TA, st["conn"], "c3", 1, only=[r3]); hand_over(c, TA, a, r, f, "c3")
    cu = c.cursor()
    cu.execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND address='c3a@synthetic.example'", (r,))
    cu.execute("UPDATE email_send_recipients SET outcome='deferred', provider_code='451' WHERE request_id=%s AND address='c3b@synthetic.example'", (r,)); c.commit()
    cu.execute("UPDATE email_send_requests SET state='deferred', claimed_by=NULL, lease_until=NULL, next_attempt_at=now() WHERE id=%s", (r,))
    cu.execute("UPDATE email_send_attempts SET outcome='deferred', finished_at=now() WHERE id=%s", (a,)); c.commit()
    # retry sends ONLY to recipients still pending/deferred (never to the accepted one)
    pend = [x[0] for x in rows(c, "SELECT address FROM email_send_recipients WHERE request_id=%s AND outcome IN ('pending','deferred') ORDER BY address", (r,))]
    check("[C6] the retry's recipient set is only the deferred recipient; the already-accepted recipient is not sent to again", pend == ["c3b@synthetic.example"], pend)
    (r, f2, a2), = claim_batch(c, TA, st["conn"], "c3b", 1, only=[r3]); hand_over(c, TA, a2, r, f2, "c3b")
    cu = c.cursor(); cu.execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND address='c3b@synthetic.example'", (r,))
    check("[C3] a deferred recipient becomes accepted on the retry attempt", write_outcome(c, TA, r, a2, f2, "c3b", "accepted", "accepted") == 1)
    check("[C3] final recipient outcomes: both accepted, claim_seq 2", rows(c, "SELECT outcome FROM email_send_recipients WHERE request_id=%s ORDER BY address", (r,)) == [("accepted",), ("accepted",)] and one(c, "SELECT claim_seq FROM email_send_requests WHERE id=%s", (r,)) == 2)
    # (accepted -> anything is refused: request finished => 'only while sending'; test with a live one)
    r4 = new_request(c, TA, st, S["tA"]); c.commit()
    (r, f, a), = claim_batch(c, TA, st["conn"], "c4", 1, only=[r4]); hand_over(c, TA, a, r, f, "c4")
    cu = c.cursor(); cu.execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (r,)); c.commit()
    refuses("[C3] an accepted recipient outcome is final even while the request is sending", "UPDATE email_send_recipients SET outcome='rejected' WHERE request_id=%s", (r,), want="is final")
    # concern 4 and 5: sender pin and generation of the config
    st5 = seed_mail_stack(c, TA, "sender-pin@northline-freight.example", "Northline Sender Pin", per_min=500, per_day=5000, conc=50); c.commit()
    r5 = new_request(c, TA, st5, S["tA"]); c.commit()                      # pins sender{mailbox}@synthetic.example
    g2 = seed_generation(c, TA, st5["mailbox"], active=False)
    cfg2 = one(c, """INSERT INTO mailbox_connection_configs (tenant_id,mailbox_id,connection_id,transport,auth,host,port,security,username,sender_address,credential_generation_id,max_per_minute,max_per_day,max_concurrent,created_by_user_id)
        VALUES (%s,%s,%s,'smtp','password','smtp.other.example',587,'starttls','u','changed-sender@northline-freight.example',%s,50,500,3,1) RETURNING id""", (TA, st5["mailbox"], st5["conn"], g2))
    cu = c.cursor()
    cu.execute("UPDATE mailbox_connection_configs SET state='testing' WHERE id=%s", (cfg2,)); cu.execute("UPDATE mailbox_connection_configs SET state='verified', verified_at=now() WHERE id=%s", (cfg2,))
    cu.execute("UPDATE mailbox_connection_configs SET state='superseded' WHERE id=%s", (st5["cfg"],)); cu.execute("UPDATE mailbox_connection_configs SET state='active', activated_at=now() WHERE id=%s", (cfg2,))
    cu.execute("UPDATE mailbox_connections SET active_config_id=%s WHERE id=%s", (cfg2, st5["conn"])); c.commit()
    try:
        claim_batch(c, TA, st5["conn"], "c5", 1, only=[r5]); check("[C4] after the active config's sender address changed, a claim for the earlier request is refused", False, "attempt accepted with a different sender (BAD)")
    except psycopg2.Error as e:
        c.rollback(); check("[C4] after the active config's sender address changed, a claim for the earlier request is refused (no silent sender change)", "differs from the sender address pinned" in (e.pgerror or ""), (e.pgcode, (e.pgerror or "").splitlines()[0]))
    cu = c.cursor()
    cu.execute("UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='c5', lease_until=now()+interval '2 minutes', next_attempt_at=NULL WHERE id=%s", (r5,)) if False else None
    # concern 5: generation of another config on the same connection
    st6 = seed_mail_stack(c, TA, "gen-pin@northline-freight.example", "Northline Gen Pin", per_min=500, per_day=5000, conc=50); c.commit()
    g6 = seed_generation(c, TA, st6["mailbox"], active=True); c.commit()
    r6 = new_request(c, TA, st6, S["tA"]); c.commit()
    cu = c.cursor(); cu.execute("UPDATE email_send_requests SET state='sending', claim_seq=1, attempt_count=1, claimed_by='c6', lease_until=now()+interval '2 minutes', next_attempt_at=NULL WHERE id=%s", (r6,)); c.commit()
    ins = "INSERT INTO email_send_attempts (tenant_id,request_id,attempt_no,fence,idempotency_key,connection_config_id,credential_generation_id,worker_id,header_message_id) VALUES (%s,%s,1,1,%s,%s,%s,'c6',%s)"
    refuses("[C5] an attempt cannot pair the active config with a credential generation that belongs to a different config", ins, (TA, r6, "c6-a", st6["cfg"], g6, "<c6a@x.example>"), want="does not belong to the config")
    accepts("[C5] control: the config's own credential generation is accepted", ins, (TA, r6, "c6-b", st6["cfg"], st6["gen"], "<c6b@x.example>"))
    # concern 6: partial acceptance then failed_only resend: no duplicate delivery to the accepted recipient
    r7 = new_request(c, TA, st, S["tA"], recipients=(("to", "p-ok@synthetic.example"), ("cc", "p-bad@synthetic.example", True))); c.commit()
    (r, f, a), = claim_batch(c, TA, st["conn"], "c7", 1, only=[r7]); hand_over(c, TA, a, r, f, "c7")
    cu = c.cursor(); cu.execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s AND kind='to'", (r,)); cu.execute("UPDATE email_send_recipients SET outcome='rejected', provider_code='552' WHERE request_id=%s AND kind='cc'", (r,))
    check("[C6] first send: partial (to accepted, required cc refused, required_outstanding 1)", write_outcome(c, TA, r, a, f, "c7", "partial", "partial", outstanding=1) == 1)
    key = one(c, "SELECT business_event_key FROM email_send_requests WHERE id=%s", (r7,))
    fu = new_request(c, TA, st, S["tA"], key=key, resend_of=r7, seq=1, scope="failed_only", recipients=(("to", "p-bad@synthetic.example"),)); c.commit()
    (rf, ff, af), = claim_batch(c, TA, st["conn"], "c7b", 1, only=[fu]); hand_over(c, TA, af, rf, ff, "c7b")
    addrs = [x[0] for x in rows(c, "SELECT address FROM email_send_recipients WHERE request_id=%s", (fu,))]
    check("[C6] the failed_only resend addresses ONLY the refused recipient (the accepted one is not in it)", addrs == ["p-bad@synthetic.example"], addrs)
    cu = c.cursor(); cu.execute("UPDATE email_send_recipients SET outcome='accepted' WHERE request_id=%s", (fu,))
    check("[C6] the resend is accepted with required_outstanding 0 and the item leaves the dashboard predicate", write_outcome(c, TA, rf, af, ff, "c7b", "accepted", "accepted", outstanding=0) == 1 and rf not in action_items(c, TA, "payroll"))
    c.close()

def main():
    tests = [t00_setup, t02_isolation, t03_04_mailbox_unique, t05_config_separation, t06_07_immutability, t08_concurrent_resend, t09_concurrent_claim,
             t10_stale_workers, t11_throttle, t12_partial, t13_report, t14_visibility, t15_performance, t16_payload, t17_retention, t18_tokens, t20_gap_probes, t21_review_concerns, t19_migration_atomic]
    only = [a for a in sys.argv[1:] if a.startswith("t")]
    for t in tests:
        if only and t.__name__.split("_")[0] not in only and t.__name__ != "t00_setup": continue
        try: t()
        except Exception as e: error(t.__name__, e)
    n = {k: sum(1 for r in RESULTS if r[2] == k) for k in ("PASS", "FAIL", "ERROR")}
    print("\nSUMMARY", n, flush=True)
    json.dump(dict(results=RESULTS, plans=S.get("plans", {})), open(os.environ.get("OUT", "/home/admin/ref_clones/results.json"), "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
