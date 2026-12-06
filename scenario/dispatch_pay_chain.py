#!/usr/bin/env python3
"""Dispatch -> mini Payroll foundation chain on DEMO (terminal only, no browser).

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
ALEX, MARCUS, BLAIR = 130, 132, 131           # Persons (driver is a role, GR-6): employee hourly, employee CPM, owner-operator CPM
TRUCK_CO_A, TRUCK_CO_B, TRUCK_OO = 11, 11, 12
TRAILER_A, TRAILER_B, TRAILER_C = 1, 2, 1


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
def setup():
    print("\n== SETUP (direct Demo edits, owner-permitted) ==")
    # Agreements: dates that cover the period, and the pay currency (test value CAD). Persons 133/134 were
    # dispatched earlier today with agreements starting 2026-12-14; their dates move so the run is not refused.
    print(sql("update compensation_profiles cp set effective_from = date '2026-12-01' from payees p "
              "where p.id = cp.payee_id and p.person_id in (132,133,134) and cp.effective_from > date '2026-12-01' returning p.person_id"), "<- effective_from moved to 2026-12-01")
    print(sql("update compensation_profiles cp set currency = 'CAD' from payees p "
              "where p.id = cp.payee_id and p.person_id in (130,131,132) and cp.currency is null returning p.person_id"), "<- pay currency CAD (test value)")
    # Fuel: clone a confirmed BVD row and set the exercise values. total = what the card was billed; the pump price
    # (retail x quantity) is what Payroll deducts for a no-discount owner-operator.
    tag = datetime.now().strftime("%m%d%H%M%S")
    fills = [  # unit, product, qty, retail, billed, currency, site, city, state
        ("201", "TA", "118.4000", "1.8890", "208.92", "CAD", "BVD NIAGARA", "Niagara Falls", "ON"),
        ("201", "TA", "96.2000", "4.0990", "381.60", "USD", "BVD BUFFALO", "Buffalo", "NY"),
        ("201", "DF", "5.0000", "4.7890", "23.20", "USD", "BVD BUFFALO", "Buffalo", "NY"),
        ("101", "TA", "140.0000", "1.8990", "251.30", "CAD", "BVD NIAGARA", "Niagara Falls", "ON"),   # company truck: never a deduction
    ]
    order = int(sql("select coalesce(max(source_row_order),0) from fuel_transactions where batch_id=21"))
    for i, (unit, prod, qty, retail, billed, cur, site, city, st) in enumerate(fills, 1):
        sql(f"""insert into fuel_transactions (tenant_id,batch_id,provider_transaction_identity,source_row_order,source_vendor,provider_event_type,
            transaction_datetime_source,transaction_timezone_source,transaction_date,transaction_datetime,unit_number_snapshot,product,quantity,
            quantity_unit,retail_amount,total_amount,currency,merchant_site,city,province_state,country,review_status,parsed_row_role,provider_raw)
            select tenant_id,batch_id,'DPC{tag}-{i}-{prod}',{order + i},source_vendor,provider_event_type,
            '{DAY} 0{6 + i}:15:00',transaction_timezone_source,date '{DAY}',timestamp with time zone '{DAY} 0{6 + i}:15:00+00','{unit}','{prod}',{qty},
            quantity_unit,{retail},{billed},'{cur}','{site}','{city}','{st}',country,'CONFIRMED','TRANSACTION','{{}}'::jsonb
            from fuel_transactions where id=70""")
    # Tolls on the owner-operator's truck (plate PB48591) dated inside the period.
    order = int(sql("select coalesce(max(source_row_order),0) from toll_transactions where batch_id=7"))
    for i, (agency, amount, cur) in enumerate([("NYSTA", "6.95", "USD"), ("NYSTA", "11.40", "USD"), ("Peace Bridge", "4.50", "USD"), ("407 ETR", "18.25", "CAD")], 1):
        sql(f"""insert into toll_transactions (tenant_id,batch_id,provider_transaction_id,source_row_order,transaction_datetime_source,transaction_date,
            transaction_datetime,truck_id,unit_number_snapshot,toll_agency_code,toll_agency_name,amount,currency,transaction_type,read_type,plate_number,
            plate_state,provider_raw)
            select tenant_id,batch_id,'DPT{tag}-{i}',{order + i},'{DAY} 1{i}:05:00',date '{DAY}',timestamp with time zone '{DAY} 1{i}:05:00+00',truck_id,
            unit_number_snapshot,'{agency[:5].upper()}','{agency}',{amount},'{cur}',transaction_type,read_type,plate_number,plate_state,'{{}}'::jsonb
            from toll_transactions where id=31""")
    print("fuel rows inserted: 4 (unit 201 x3, unit 101 x1); toll rows inserted: 4 (plate PB48591)")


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


def dispatch():
    print("\n== DISPATCH (live API) ==")
    stamp = datetime.now().strftime("%m%d%H%M")
    T, B, H, AL = a.TORONTO, a.BUFFALO, a.HAMILTON, a.ALBANY
    out = {}
    # Alex: employee, hourly, company truck
    l1 = a.new_load(f"DPC-{stamp}01", "CAD", "1450.00", "1250.00", H, T, "Steel fasteners")
    t1 = a.new_trip([l1["id"]]); deliver(t1, l1, ALEX, TRUCK_CO_A, TRAILER_A)
    a.step("hours 08:30", "POST", f"/trips/{t1['id']}/hours", {"started_at": f"{DAY}T06:00:00Z", "ended_at": f"{DAY}T14:30:00Z",
           "provenance": "Driver log signed by the dispatcher"})
    a.step("complete trip (Alex)", "POST", f"/trips/{t1['id']}/complete", {})
    out["alex"] = {"trip": t1["id"], "hours": D("8.5")}
    # Marcus: employee, per mile, loaded and empty
    l2 = a.new_load(f"DPC-{stamp}02", "CAD", "1980.00", "1750.00", T, B, "Packaged beverages")
    t2 = a.new_trip([l2["id"]]); deliver(t2, l2, MARCUS, TRUCK_CO_B, TRAILER_B)
    miles(t2["id"], l2["id"], "loaded", D("310.0"), "Mississauga, ON", "Buffalo, NY")
    miles(t2["id"], None, "empty", D("85.0"), "Buffalo, NY", "Hamilton, ON")
    a.step("complete trip (Marcus)", "POST", f"/trips/{t2['id']}/complete", {})
    out["marcus"] = {"trip": t2["id"], "loaded": D("310.0"), "empty": D("85.0")}
    # Blair: owner-operator, one Trip, two Loads (USD and CAD), POD cleared
    l3 = a.new_load(f"DPC-{stamp}03", "USD", "2400.00", "2150.00", T, AL, "Frozen bakery")
    l4 = a.new_load(f"DPC-{stamp}04", "CAD", "1700.00", "1500.00", AL, H, "Paper goods")
    t3 = a.new_trip([l3["id"], l4["id"]]); a.assign(t3["id"], BLAIR, TRUCK_OO, TRAILER_C)
    a.step("start trip (Blair)", "POST", f"/trips/{t3['id']}/execution-signal", {"source": "dispatcher_manual"})
    for ld in (l3, l4):
        a.step(f"accept custody load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/accept-custody", {})
        a.step(f"final delivery load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/final-delivery", {})
    miles(t3["id"], l3["id"], "loaded", D("410.0"), "Mississauga, ON", "Albany, NY")
    miles(t3["id"], l4["id"], "loaded", D("265.0"), "Albany, NY", "Hamilton, ON")
    miles(t3["id"], None, "empty", D("60.0"), "Hamilton, ON", "Mississauga, ON")
    for ld in (l3, l4):
        pod = upload_pod(ld["id"], f"BOL_signed_{ld['load_number']}.pdf")
        a.step(f"clear POD load {ld['id']}", "POST", f"/loads/{ld['id']}/pod/{pod}/review", {"decision": "cleared", "note": "Signed by receiver, legible"})
    a.step("complete trip (Blair)", "POST", f"/trips/{t3['id']}/complete", {})
    out["blair"] = {"trip": t3["id"], "loaded": D("675.0"), "empty": D("60.0")}
    return out


# ----------------------------------------------------------------------------------------------- payroll
def payroll():
    print("\n== PAYROLL (existing pay-run service) ==")
    run = a.step("create pay run for the period", "POST", "/pay-runs", {"period_start": DAY, "period_end": DAY})
    a.created.setdefault("pay_runs", []).append(run["id"])
    return run


def check_statement(run, person_id, expect):
    """Reusable validator: `expect` holds independently computed figures for one Person."""
    st = next((s for s in run["statements"] if s["person_id"] == person_id), None)
    a.check(f"statement exists for person {person_id}", st is not None)
    lines = st["lines"]
    earn = sum((D(str(l["amount"])) for l in lines if l["kind"] == "earning"), D("0"))
    a.check(f"person {person_id} earnings {expect['earnings']}", money(earn) == expect["earnings"], f"got {earn}")
    ded = {}
    for l in lines:
        if l["kind"] == "deduction":
            ded[l["currency"]] = ded.get(l["currency"], D("0")) + D(str(l["amount"]))
    a.check(f"person {person_id} fuel deductions {expect['deductions']}", {k: money(v) for k, v in ded.items()} == expect["deductions"], f"got {ded}")
    return st


# ----------------------------------------------------------------------------------------------- wireframe
W = 104


def row(text="", fill=" "):
    return "| " + text.ljust(W - 4, fill)[:W - 4] + " |"


def rule(ch="-"):
    return "+" + ch * (W - 2) + "+"


def wireframe(st, run, kind):
    t = st["terms"]
    rec = st["records"]
    trips = rec["trips"]
    lm = sum(D(str(x["loaded_miles"])) for x in trips); em = sum(D(str(x["empty_miles"])) for x in trips); hrs = sum(D(str(x["hours"])) for x in trips)
    cur = t.get("currency") or "none"
    print(rule("="))
    print(row(("OWNER-OPERATOR SETTLEMENT STATEMENT" if kind == "oo" else "PAY STUB") + "  -  DRAFT, NOT FOR PAYMENT"))
    print(rule("="))
    print(row(f"{st['name']}   (Person {st['person_id']})"))
    print(row(f"Agreement: {t['worker_type']} / {t['method']}   Pay currency: {cur}   From {t['effective_from']}"))
    print(row(f"Period: {run['period_start']} to {run['period_end']}    Pay run #{run['id']} ({run['status']})"))
    print(rule())
    print(row("OPERATIONS FROM DISPATCH"))
    for x in trips:
        print(row(f"  {x['trip_number']}  Loads {', '.join(x['loads'])}   loaded {x['loaded_miles']} mi   empty {x['empty_miles']} mi   hours {x['hours']}"))
    print(row(f"  TOTAL   loaded miles {lm}   empty miles {em}   hours {hrs}"))
    print(rule())
    print(row("EARNINGS"))
    earn = [l for l in st["lines"] if l["kind"] == "earning"]
    for l in earn:
        q = f"{l['quantity']} x {l['rate']}" if l["quantity"] is not None else ""
        print(row(f"  {l['description'][:60]:<60} {q:>16} {l['amount']:>9.2f} {l['currency'] or '-'}"))
    if not earn:
        print(row("  none"))
    print(row("DEDUCTIONS"))
    ded = [l for l in st["lines"] if l["kind"] == "deduction"]
    for l in ded:
        print(row(f"  FUEL {l['description'][:70]:<70} {'':>3}-{l['amount']:>9.2f} {l['currency']}"))
    if kind == "oo" or rec["tolls"] or rec["fuel"]:
        if not ded:
            print(row("  fuel: none deducted"))
    tolls = {}
    for tl in rec["tolls"]:
        tolls[tl["currency"]] = tolls.get(tl["currency"], D("0")) + D(str(tl["amount"]))
    if tolls:
        print(row("  TOLLS on record (listed, NOT deducted: payer not recorded at hiring, Tolls rule):"))
        for c, v in tolls.items():
            print(row(f"     {len([x for x in rec['tolls'] if x['currency'] == c])} toll(s) {c} {v:.2f}"))
    elif kind == "oo":
        print(row("  tolls: none on record"))
    if kind != "oo" and rec["fuel"]:
        print(row("  fuel on record for this Person's trucks: company truck, not a deduction"))
    print(rule())
    print(row("TOTALS BY CURRENCY (currencies are never netted against each other)"))
    totals = {}
    for l in st["lines"]:
        d = totals.setdefault(l["currency"] or "none", {"e": D("0"), "d": D("0")})
        d["e" if l["kind"] == "earning" else "d"] += D(str(l["amount"]))
    for c, v in totals.items():
        net = v["e"] - v["d"]
        if net >= 0:
            bal = f"net payable {net:.2f}"
        else:
            bal = f"SHORTFALL {(-net):.2f} carried to next settlement in {c}"
        print(row(f"  {c}: earnings {v['e']:.2f}   deductions {v['d']:.2f}   {bal}"))
    print(rule())
    print(row("SETTLEMENT: " + st["settlement_status"] + " - " + st["settlement_reason"]))
    for b in st["blockers"]:
        if "toll" not in b.lower() or kind != "oo":
            print(row("  note: " + b))
    print(rule("="))
    print()


# ----------------------------------------------------------------------------------------------- main
if __name__ == "__main__":
    a.login()
    if "--pay-only" not in sys.argv:  # re-run Payroll alone on the records already created today
        setup()
        dispatch()
    run = a.call("GET", f"/pay-runs/{sys.argv[sys.argv.index('--show') + 1]}")[1] if "--show" in sys.argv else payroll()
    print("\n== INDEPENDENT CHECK (expected figures from inputs and source tables) ==")
    # Fuel expected: pump price x quantity for unit 201 inserted fills, per currency (no-discount owner-operator).
    fuel_cad = money(D("1.8890") * D("118.4"))
    fuel_usd = money(D("4.0990") * D("96.2")) + money(D("4.7890") * D("5.0"))
    check = {
        ALEX: {"earnings": money(D("8.5") * D("25.00")), "deductions": {}},
        MARCUS: {"earnings": money(D("310.0") * D("0.65") + D("85.0") * D("0.55")), "deductions": {}},
        BLAIR: {"earnings": money(D("675.0") * D("1.5") + D("60.0") * D("1.2")), "deductions": {"CAD": fuel_cad, "USD": fuel_usd}},
    }
    for pid, exp in check.items():
        check_statement(run, pid, exp)
    print()
    for pid, kind in ((ALEX, "emp"), (MARCUS, "emp"), (BLAIR, "oo")):
        wireframe(next(s for s in run["statements"] if s["person_id"] == pid), run, kind)
    others = [s["name"] for s in run["statements"] if s["person_id"] not in check]
    if others:
        print("Also on this run (earlier dispatch today, percent-of-revenue agreements, method not built in mini Payroll):", ", ".join(others))
    a.finish(0)
