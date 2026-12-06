#!/usr/bin/env python3
"""Dispatch -> Payroll chain on DEMO for the three methods: hourly, per mile, owner-operator Company Commission.

    python3 scenario/dispatch_pay_chain.py

1. Setup (owner permission 2026-12-06): agreement dates/currency on existing Demo people; Fuel and Toll rows inserted
   directly (no parsers) with dates inside the pay period.
2. Dispatch through the live API: Loads, Trips, assignment, custody, delivery, POD, Trip miles and hours.
3. Payroll: the EXISTING pay-run service (POST /pay-runs) is the mini Payroll. Nothing is re-implemented here.
4. Independent check: expected figures are computed from the inputs below and from the source tables, then compared
   with what Payroll produced. Reuse `run_chain` pieces and `check_statement` for each later Dispatch scenario.
5. Prints the paystub / owner-operator settlement wireframe.

Test values (rates, quantities, prices) are exercise inputs, not the owner's terms. Pay currency CAD is a test value:
the company currency is not yet confirmed (Payroll MASTER 3H).
"""
import json, os, subprocess, sys, uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import api_chain as a  # noqa: E402  (call, step, check, new_load, assign, new_trip, created, locations)

D = Decimal
SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
TODAY = datetime.now(timezone.utc).date()
DAY = TODAY.isoformat()
ALEX, MARCUS, SOFIA, ARJUN, BLAIR = 130, 132, 134, 136, 131           # Persons (driver is a role, GR-6): employee hourly, employee per mile, owner-operator on commission
TRUCK_CO_A, TRUCK_CO_B = 11, 11
TRAILER_A, TRAILER_B, TRAILER_C = 1, 2, 1
PERIOD = ("2026-11-30", "2026-12-13")   # a real two-week pay period (Monday to Sunday); payday Fri Dec 18 with a 1-week hold
BANK_RATE = D("1.3950")   # typed on the pay run (CAD per 1 USD); an exercise value


def sql(statement: str) -> str:
    return subprocess.run(["docker", "exec", "truckerp-postgres", "psql", "-U", "postgres", "-d", "tenant_demo", "-At", "-F", "|", "-c", statement],
                          capture_output=True, text=True, check=True).stdout.strip()


def money(x) -> Decimal:
    return D(x).quantize(D("0.01"), ROUND_HALF_UP)


def multipart(path, filename):
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n').encode() \
        + open(path, "rb").read() + f"\r\n--{b}--\r\n".encode()
    import urllib.request
    h = {"Host": a.HOST, "Origin": f"https://{a.HOST}", "Content-Type": f"multipart/form-data; boundary={b}",
         "Cookie": "; ".join(f"{k}={v}" for k, v in a.cookies.items()), "X-CSRF-Token": a.cookies.get("csrf_token", "")}
    return body, h


def upload_pod(load_id, name):
    import urllib.request
    body, h = multipart(os.path.join(SAMPLES, "POD_TEST_RC_1001.pdf"), name)
    req = urllib.request.Request(f"https://127.0.0.1/api/v1/loads/{load_id}/pod", method="POST", data=body, headers=h)
    try:
        res = urllib.request.urlopen(req, timeout=60, context=a.CTX)
    except urllib.error.HTTPError as e:
        res = e
    out = json.loads(res.read())
    a.check(f"POD uploaded for load {load_id}", res.status == 201, out)
    return out["id"]


# ----------------------------------------------------------------------------------------------- setup
FILLS = [  # unit, product, qty, retail per unit, billed, currency, site, city, state
    ("301", "TA", "380.0000", "1.8890", "640.10", "CAD", "BVD NIAGARA", "Niagara Falls", "ON"),
    ("301", "TA", "372.0000", "1.8990", "633.20", "CAD", "BVD LONDON", "London", "ON"),
    ("301", "TA", "96.2000", "4.0990", "381.60", "USD", "BVD BUFFALO", "Buffalo", "NY"),
    ("301", "DF", "5.0000", "4.7890", "23.20", "USD", "BVD BUFFALO", "Buffalo", "NY"),
    ("201", "DF", "25.0000", "4.0000", "100.00", "USD", "BVD BUFFALO", "Buffalo", "NY"),     # Blair's own truck, per-mile owner-operator
    ("201", "TA", "200.0000", "1.9000", "380.00", "CAD", "BVD LONDON", "London", "ON"),
    ("101", "DF", "100.0000", "4.0000", "400.00", "USD", "BVD BUFFALO", "Buffalo", "NY"),   # company truck: Driver Inc. has no deductions
    ("101", "TA", "140.0000", "1.8990", "251.30", "CAD", "BVD NIAGARA", "Niagara Falls", "ON"),   # company truck: never a deduction
]
TOLLS_CO = [("NYSTA", "50.00", "USD")]   # on company truck 101
TOLLS = [("NYSTA", "6.95", "USD"), ("NYSTA", "11.40", "USD"), ("Peace Bridge", "4.50", "USD"), ("407 ETR", "18.25", "CAD")]


def setup():
    print("\n== SETUP (direct Demo edits, owner-permitted) ==")
    # Earlier chain records of today move to yesterday so this run's period holds only this exercise.
    # Chain records from earlier runs (id 38 on) that fall in this pay period move two weeks back, so the period holds only this run.
    first = PERIOD[0]
    sql(f"update trips set completed_at = completed_at - interval '14 days', assigned_at = assigned_at - interval '14 days' "
        f"where id >= 35 and completed_at >= date '{first}'")
    sql(f"update work_hours set started_at = started_at - interval '14 days', ended_at = ended_at - interval '14 days' where started_at >= date '{first}'")
    sql(f"update fuel_transactions set transaction_date = transaction_date - 14, transaction_datetime = transaction_datetime - interval '14 days' "
        f"where (provider_transaction_identity like 'DPC%' or id in (65, 66, 68)) and transaction_date >= date '{first}'")
    sql(f"update toll_transactions set transaction_date = transaction_date - 14, transaction_datetime = transaction_datetime - interval '14 days' "
        f"where provider_transaction_id like 'DPT%' and transaction_date >= date '{first}'")
    # Driver Inc agreement: in force from the period start, tolls and ELD agreed (fixed CAD 35 a month, not the supplier's cost)
    sql("update compensation_profiles cp set agreed_terms = jsonb_set(agreed_terms, '{start_date}', '\"2026-12-01\"') from payees p where p.id = cp.payee_id and p.person_id in (134, 136)")
    sql("update compensation_profiles cp set effective_from = '2026-12-01', agreed_terms = jsonb_set(agreed_terms, '{deductions}', "
        "'[{\"key\":\"eld\",\"per\":\"per month\",\"mode\":null,\"payer\":\"oo\",\"amount\":\"35\",\"due_day\":null,\"due_date\":null},"
        "{\"key\":\"tolls\",\"per\":null,\"mode\":null,\"payer\":\"oo\",\"amount\":null,\"due_day\":null,\"due_date\":null}]'::jsonb) "
        "from payees p where p.id = cp.payee_id and p.person_id = 136")
    # The owner-operator's own truck, through the Fleet API (ownership history is written by Fleet).
    if not sql("select id from trucks where owner_person_id = 134"):
        a.step("create Sofia's truck", "POST", "/trucks", {
            "ownership_type": "owner_operator", "owner_person_id": SOFIA, "unit_number": "301", "vin": "1FUJGLDR5MLNA4821", "year": 2021,
            "make": "Freightliner", "model": "Cascadia", "plate_number": "CJKP482", "plate_region": "ON", "status": "active"})
    truck = int(sql("select id from trucks where owner_person_id = 134 order by id desc limit 1"))
    plate = sql(f"select plate_number from trucks where id = {truck}")
    plate101 = sql("select plate_number from trucks where id = 11")
    tag = datetime.now().strftime("%m%d%H%M%S")
    order = int(sql("select coalesce(max(source_row_order),0) from fuel_transactions where batch_id=21"))
    for i, (unit, prod, qty, retail, billed, cur, site, city, st) in enumerate(FILLS, 1):
        sql(f"""insert into fuel_transactions (tenant_id,batch_id,provider_transaction_identity,source_row_order,source_vendor,provider_event_type,
            transaction_datetime_source,transaction_timezone_source,transaction_date,transaction_datetime,unit_number_snapshot,product,quantity,
            quantity_unit,retail_amount,total_amount,currency,merchant_site,city,province_state,country,review_status,parsed_row_role,provider_raw)
            select tenant_id,batch_id,'DPC{tag}-{i}-{prod}',{order + i},source_vendor,provider_event_type,
            '{DAY} {5 + i:02d}:15:00',transaction_timezone_source,date '{DAY}',timestamp with time zone '{DAY} {5 + i:02d}:15:00+00','{unit}','{prod}',{qty},
            quantity_unit,{retail},{billed},'{cur}','{site}','{city}','{st}',country,'CONFIRMED','TRANSACTION','{{}}'::jsonb
            from fuel_transactions where id=70""")
    order = int(sql("select coalesce(max(source_row_order),0) from toll_transactions where batch_id=7"))
    for i, (agency, amount, cur, unit) in enumerate([(*x, '301') for x in TOLLS] + [(*x, '101') for x in TOLLS_CO], 1):
        sql(f"""insert into toll_transactions (tenant_id,batch_id,provider_transaction_id,source_row_order,transaction_datetime_source,transaction_date,
            transaction_datetime,truck_id,unit_number_snapshot,toll_agency_code,toll_agency_name,amount,currency,transaction_type,read_type,plate_number,
            plate_state,provider_raw)
            select tenant_id,batch_id,'DPT{tag}-{i}',{order + i},'{DAY} 1{i}:05:00',date '{DAY}',timestamp with time zone '{DAY} 1{i}:05:00+00',{truck if unit == '301' else 11},
            '{unit}','{agency[:5].upper()}','{agency}',{amount},'{cur}',transaction_type,read_type,'{plate if unit == '301' else plate101}',plate_state,'{{}}'::jsonb
            from toll_transactions where id=31""")
    print(f"truck {truck} (unit 301, plate {plate}); fuel rows {len(FILLS)}; toll rows {len(TOLLS) + len(TOLLS_CO)}")
    return truck


# ----------------------------------------------------------------------------------------------- dispatch
def deliver(trip, load, person, truck, trailer):
    a.assign(trip["id"], person, truck, trailer)
    a.step(f"start trip {trip['id']}", "POST", f"/trips/{trip['id']}/execution-signal", {"source": "dispatcher_manual"})
    a.step(f"accept custody load {load['id']}", "POST", f"/trips/{trip['id']}/loads/{load['id']}/accept-custody", {})
    a.step(f"final delivery load {load['id']}", "POST", f"/trips/{trip['id']}/loads/{load['id']}/final-delivery", {})


def miles(trip_id, load_id, movement, qty, origin, dest):
    a.step(f"{movement} miles {qty} trip {trip_id}", "POST", f"/trips/{trip_id}/miles",
           {"load_id": load_id, "movement": movement, "miles": str(qty), "origin": origin, "destination": dest,
            "provenance": "Dispatcher entry from the signed BOL and odometer log"})


def dispatch(truck):
    print("\n== DISPATCH (live API) ==")
    stamp = datetime.now().strftime("%m%d%H%M")
    T, B, H, AL = a.TORONTO, a.BUFFALO, a.HAMILTON, a.ALBANY
    # 1. hourly employee on a company truck
    l1 = a.new_load(f"DPC-{stamp}01", "CAD", "1450.00", "1250.00", H, T, "Steel fasteners")
    t1 = a.new_trip([l1["id"]]); deliver(t1, l1, ALEX, TRUCK_CO_A, TRAILER_A)
    a.step("hours 08:30", "POST", f"/trips/{t1['id']}/hours", {"started_at": f"{DAY}T06:00:00Z", "ended_at": f"{DAY}T14:30:00Z",
           "provenance": "Driver log signed by the dispatcher"})
    a.step("complete trip (hourly)", "POST", f"/trips/{t1['id']}/complete", {})
    # 2. per-mile employee, loaded and empty miles
    l2 = a.new_load(f"DPC-{stamp}02", "CAD", "1980.00", "1750.00", T, B, "Packaged beverages")
    t2 = a.new_trip([l2["id"]]); deliver(t2, l2, MARCUS, TRUCK_CO_B, TRAILER_B)
    miles(t2["id"], l2["id"], "loaded", D("310.0"), "Mississauga, ON", "Buffalo, NY")
    miles(t2["id"], None, "empty", D("85.0"), "Buffalo, NY", "Hamilton, ON")
    a.step("complete trip (per mile)", "POST", f"/trips/{t2['id']}/complete", {})
    # 2b. Driver Inc on a company truck: per mile, charged fuel and tolls in company currency, fixed ELD charge
    l5 = a.new_load(f"DPC-{stamp}05", "USD", "2900.00", "2600.00", T, AL, "Canned vegetables")
    t5 = a.new_trip([l5["id"]]); deliver(t5, l5, ARJUN, TRUCK_CO_A, TRAILER_B)
    miles(t5["id"], l5["id"], "loaded", D("1400.0"), "Mississauga, ON", "Albany, NY")
    miles(t5["id"], None, "empty", D("200.0"), "Albany, NY", "Hamilton, ON")
    a.step("complete trip (driver inc)", "POST", f"/trips/{t5['id']}/complete", {})
    # 2c. owner-operator per mile on his own truck: paid in company currency, charged fuel in both currencies
    l6 = a.new_load(f"DPC-{stamp}06", "USD", "2100.00", "1850.00", H, B, "Roofing shingles")
    t6 = a.new_trip([l6["id"]]); deliver(t6, l6, BLAIR, 12, TRAILER_A)
    miles(t6["id"], l6["id"], "loaded", D("380.0"), "Hamilton, ON", "Buffalo, NY")
    miles(t6["id"], None, "empty", D("40.0"), "Buffalo, NY", "Mississauga, ON")
    pod = upload_pod(l6["id"], f"BOL_signed_{l6['load_number']}.pdf")   # an owner-operator is paid on cleared PODs
    a.step(f"clear POD load {l6['id']}", "POST", f"/loads/{l6['id']}/pod/{pod}/review", {"decision": "cleared", "note": "Signed by receiver, legible"})
    a.step("complete trip (owner-operator per mile)", "POST", f"/trips/{t6['id']}/complete", {})
    # 3. owner-operator on commission: one Trip, a USD Load and a CAD Load, POD cleared
    l3 = a.new_load(f"DPC-{stamp}03", "USD", "2600.00", "2300.00", T, AL, "Frozen bakery")
    l4 = a.new_load(f"DPC-{stamp}04", "CAD", "1700.00", "1500.00", AL, H, "Paper goods")
    t3 = a.new_trip([l3["id"], l4["id"]]); a.assign(t3["id"], SOFIA, truck, TRAILER_C)
    a.step("start trip (commission)", "POST", f"/trips/{t3['id']}/execution-signal", {"source": "dispatcher_manual"})
    for ld in (l3, l4):
        a.step(f"accept custody load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/accept-custody", {})
        a.step(f"final delivery load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/final-delivery", {})
    for ld in (l3, l4):
        pod = upload_pod(ld["id"], f"BOL_signed_{ld['load_number']}.pdf")
        a.step(f"clear POD load {ld['id']}", "POST", f"/loads/{ld['id']}/pod/{pod}/review", {"decision": "cleared", "note": "Signed by receiver, legible"})
    a.step("complete trip (commission)", "POST", f"/trips/{t3['id']}/complete", {})


# ----------------------------------------------------------------------------------------------- payroll
def payroll():
    print("\n== PAYROLL (existing pay-run service) ==")
    run = a.step("create pay run for the period", "POST", "/pay-runs", {"period_start": PERIOD[0], "period_end": PERIOD[1], "bank_rate_usd_cad": str(BANK_RATE)})
    a.created.setdefault("pay_runs", []).append(run["id"])
    return run


def expected():
    """Figures worked out by hand from the inputs above, without calling Payroll code."""
    fuel_cad = money(D("1.8890") * D("380.0")) + money(D("1.8990") * D("372.0"))
    fuel_usd = money(D("4.0990") * D("96.2")) + money(D("4.7890") * D("5.0"))
    toll_usd = sum(D(x[1]) for x in TOLLS if x[2] == "USD"); toll_cad = sum(D(x[1]) for x in TOLLS if x[2] == "CAD")
    gross_usd, gross_cad = D("2300.00"), D("1500.00")
    net_usd, net_cad = money(gross_usd * D("0.90")), money(gross_cad * D("0.90"))
    park = money(D("250") / 2)
    insurance = D("1500.00")   # per month, due day 15: Dec paydays are the 18th and 31st, none on or before the 15th -> first pay of the month
    ded_cad = fuel_cad + money(toll_cad) + park + insurance
    ded_usd = fuel_usd + money(toll_usd)
    bal_cad, bal_usd = net_cad - ded_cad, net_usd - ded_usd
    usd_taken = money(-bal_cad / BANK_RATE) if bal_cad < 0 else D("0")
    blair_earn = money(D("380.0") * D("1.50") + D("40.0") * D("1.20"))
    blair_cad, blair_usd = money(D("1.9000") * D("200.0")), money(D("4.0000") * D("25.0"))
    blair_conv = money(blair_usd * BANK_RATE)   # the USD fuel has no USD earnings: CAD covers it at the typed rate
    return {
        ARJUN: {"earnings": {"CAD": money(D("1400.0") * D("0.68") + D("200.0") * D("0.55"))}, "deductions": {}},
        BLAIR: {"earnings": {"CAD": blair_earn}, "deductions": {"CAD": blair_cad, "USD": blair_usd},
                "payout": {"CAD": money(blair_earn - blair_cad - blair_conv)}, "usd_taken": blair_conv},
        ALEX: {"earnings": {"CAD": money(D("8.5") * D("25.00"))}, "deductions": {}},
        MARCUS: {"earnings": {"CAD": money(D("310.0") * D("0.65") + D("85.0") * D("0.55"))}, "deductions": {}},
        SOFIA: {"earnings": {"USD": net_usd, "CAD": net_cad},
                "deductions": {"CAD": ded_cad, "USD": ded_usd},
                "payout": {"USD": money(bal_usd - usd_taken)}, "usd_taken": usd_taken},
    }


def check_statement(run, person_id, expect):
    """Reusable validator: independently computed figures for one Person against what Payroll produced."""
    st = next((s for s in run["statements"] if s["person_id"] == person_id), None)
    a.check(f"statement exists for person {person_id}", st is not None)
    if person_id in (ARJUN, SOFIA):
        a.check(f"person {person_id} payday is Fri 2026-12-18 (period end Sun Dec 13 + Friday + 1 week hold)", st["terms"]["payday"] == "2026-12-18", st["terms"].get("payday"))
    for kind, key in (("earning", "earnings"), ("deduction", "deductions")):
        got = {}
        for l in st["lines"]:
            if l["kind"] == kind:
                got[l["currency"]] = got.get(l["currency"], D("0")) + D(str(l["amount"]))
        a.check(f"person {person_id} {key} by currency {expect[key]}", {k: money(v) for k, v in got.items()} == expect[key], f"got {got}")
    if "payout" in expect:
        pay = {k: D(str(v)) for k, v in st["settlement"]["payout"].items()}
        a.check(f"person {person_id} payout {expect['payout']} (after USD {expect['usd_taken']} converted to cover the CAD shortfall)",
                pay == expect["payout"], f"got {pay} {st['settlement']['conversions']}")
    return st


# ----------------------------------------------------------------------------------------------- wireframe
W = 140


def row(text="", fill=" "):
    return "| " + text.ljust(W - 4, fill)[:W - 4] + " |"


def rule(ch="-"):
    return "+" + ch * (W - 2) + "+"


def d(x):
    return str(x)[:10] if x else "    -     "


def src(l):
    return f"[{l['source_module']} #{l['source_id']}]"


def wireframe(st, run):
    t, rec = st["terms"], st["records"]
    kind = "oo" if t["worker_type"] == "OWNER_OPERATOR" else "emp"
    method = {"HOURLY": "Hourly", "CPM": "Per mile (loaded and empty)", "PERCENT_REVENUE": f"Company Commission {((1 - D(t['percent_paid'])) * 100).normalize():f}%" if t.get("percent_paid") else "Commission"}[t["method"]]
    print(rule("="))
    print(row(("OWNER-OPERATOR SETTLEMENT STATEMENT" if kind == "oo" else "PAY STUB") + f"   Pay statement #{st['id']}   DRAFT"))
    print(rule("="))
    print(row(f"Pay to   {st['name']}  (Person {st['person_id']})"))
    print(row(f"Agreement   {t['worker_type'].replace('_', ' ').title()} - {method}   effective {t['effective_from']}   pay currency {t.get('currency') or 'not set'}"))
    print(row(f"Period   {run['period_start']} to {run['period_end']}     Pay run #{run['id']}"))
    print(rule())
    print(row("1 - TRIPS"))
    for tr in rec["trips"]:
        print(row(f"Trip {tr['trip_number']}   Truck {tr['truck_unit'] or '-'} / Trailer {tr['trailer_id'] or '-'}   hours {tr['hours']}"))
        for ld in tr["loads_detail"]:
            amt = f"{ld['currency'] or '-'} {ld['customer_rate']}" if kind == "oo" and t["method"] == "PERCENT_REVENUE" else ""
            print(row(f"  Load {ld['load_number']}   broker # {ld['broker_ref'] or '-'}   {amt}"))
            for sp in ld["stops"]:
                print(row(f"    {sp['type'][:1]}  {((sp['facility'] or '') + ' - ' + (sp['city'] or '') + ' ' + (sp['state'] or ''))[:58]:<58} {d(sp['date'] or sp['appointment'])}"))
        for m in tr["miles_detail"]:
            print(row(f"    miles  {m['movement']:<6} {str(m['miles']):>7}   {m['origin']} -> {m['destination']}   [trip_miles #{m['id']}]"))
        print(row(f"  trip totals: loaded {tr['loaded_miles']} mi, empty {tr['empty_miles']} mi, hours {tr['hours']}"))
    print(rule())
    earn = [l for l in st["lines"] if l["kind"] == "earning"]
    if t["method"] == "PERCENT_REVENUE":
        print(row("2 - GROSS, COMMISSION AND NET (each Load in its own currency)"))
        cur = {}
        for l in earn:
            g = D(str(l["quantity"])); n = D(str(l["amount"]))
            c = cur.setdefault(l["currency"], [D("0"), D("0")]); c[0] += g; c[1] += n
        print(row(f"{'':<26}" + "".join(f"{c:>14}" for c in cur)))
        print(row(f"{'Gross':<26}" + "".join(f"{v[0]:>14.2f}" for v in cur.values())))
        print(row(f"{'Company commission':<26}" + "".join(f"{-(v[0] - v[1]):>14.2f}" for v in cur.values())))
        print(row(f"{'Net':<26}" + "".join(f"{v[1]:>14.2f}" for v in cur.values())))
        for l in earn:
            print(row(f"   {l['description'][:80]}  {src(l)}"))
    else:
        print(row("2 - EARNINGS"))
        for l in earn:
            q = f"{l['quantity']} x {l['rate']}" if l["quantity"] is not None else ""
            print(row(f"   {l['description'][:56]:<56} {q:>14} {l['amount']:>10.2f} {l['currency'] or '-'}  {src(l)}"))
    print(rule())
    print(row("3 - DEDUCTIONS"))
    ded = [l for l in st["lines"] if l["kind"] == "deduction"]
    for l in ded:
        label = {"fuel_transaction": "Fuel", "toll_transaction": "Tolls", "agreement": "Agreement"}.get(l["source_module"], l["source_module"])
        print(row(f"   {label:<9} {l['description'][:62]:<62} -{l['amount']:>9.2f} {l['currency'] or '-'}  {src(l)}"))
    if not ded:
        print(row("   none" + ("  (company truck: fuel and tolls are company expenses)" if kind == "emp" else "")))
    sett = st["settlement"]
    for cv in sett["conversions"]:
        print(row(f"   Balance converted: {cv['to']} {cv['to_amount']:.2f} = {cv['from']} {cv['from_amount']:.2f}   (bank rate typed on pay run #{run['id']}; not printed on the statement)"))
    print(rule())
    print(row("4 - PAYOUT"))
    totals = {}
    for l in st["lines"]:
        x = totals.setdefault(l["currency"] or "none", [D("0"), D("0")])
        x[0 if l["kind"] == "earning" else 1] += D(str(l["amount"]))
    print(row(f"{'':<14}" + "".join(f"{c:>14}" for c in totals)))
    print(row(f"{'Earnings':<14}" + "".join(f"{v[0]:>14.2f}" for v in totals.values())))
    print(row(f"{'Deductions':<14}" + "".join(f"{-v[1]:>14.2f}" for v in totals.values())))
    paid = sett["payout"]; short = sett["shortfall"]
    print(row(f"{'Payout':<14}" + "".join(f"{D(str(paid.get(c, 0))):>14.2f}" for c in totals)))
    for c, v in short.items():
        print(row(f"   SHORTFALL {v} {c} carried to the next settlement in {c}"))
    print(rule())
    print(row("Settlement: " + st["settlement_status"] + " - " + st["settlement_reason"][:80]))
    for b in st["blockers"]:
        print(row("  note: " + b))
    print(row("Read-only. Fix at the source; a draft picks up the change. Draft, not for payment."))
    print(rule("="))
    print()


# ----------------------------------------------------------------------------------------------- main
if __name__ == "__main__":
    a.login()
    if "--pay-only" not in sys.argv:
        truck = setup()
        dispatch(truck)
    run = a.call("GET", f"/pay-runs/{sys.argv[sys.argv.index('--show') + 1]}")[1] if "--show" in sys.argv else payroll()
    print("\n== INDEPENDENT CHECK (figures worked out from the inputs, not by Payroll) ==")
    exp = expected()
    for pid, e in exp.items():
        check_statement(run, pid, e)
    print()
    for pid in (ALEX, MARCUS, ARJUN, BLAIR, SOFIA):
        wireframe(next(s for s in run["statements"] if s["person_id"] == pid), run)
    a.finish(0)
