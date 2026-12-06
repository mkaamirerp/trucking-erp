#!/usr/bin/env python3
"""Dispatch chain through the live Demo API only (no browser). Takes seconds.

    python3 scenario/api_chain.py

Creates NEW real-looking Loads and Trips on Demo as the Demo admin and ends every one completed or cancelled.
Nothing existing is edited or deleted. Credentials: ~/f01/demo_admin.json (never printed).
"""
import json, os, ssl, sys, urllib.request
from datetime import datetime, timedelta, timezone

HOST = "demo.truckerp.me"
CTX = ssl._create_unverified_context()
cookies: dict[str, str] = {}
results: list[tuple[str, str]] = []
created = {"loads": [], "trips": [], "plans": []}


def call(method, path, body=None):
    h = {"Host": HOST, "Origin": f"https://{HOST}"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    if cookies:
        h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
        if "csrf_token" in cookies:
            h["X-CSRF-Token"] = cookies["csrf_token"]
    req = urllib.request.Request("https://127.0.0.1/api/v1" + path, method=method, data=data, headers=h)
    try:
        res = urllib.request.urlopen(req, timeout=60, context=CTX)
    except urllib.error.HTTPError as e:
        res = e
    for c in res.headers.get_all("Set-Cookie") or []:
        k, v = c.split(";", 1)[0].split("=", 1)
        cookies[k] = v
    raw = res.read()
    try:
        return res.status, json.loads(raw)
    except ValueError:
        return res.status, raw[:200]


def step(name, method, path, body=None, expect=(200, 201)):
    status, out = call(method, path, body)
    ok = status in expect
    results.append(("PASS" if ok else "FAIL", name))
    print(("PASS " if ok else "FAIL ") + f"{status} {name}" + ("" if ok else "  " + json.dumps(out, default=str)[:400]))
    if not ok:
        finish(1)
    return out


def check(name, cond, detail=""):
    results.append(("PASS" if cond else "FAIL", name))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        finish(1)


def finish(code=0):
    print(f"\n{sum(1 for r in results if r[0] == 'PASS')} passed, {sum(1 for r in results if r[0] == 'FAIL')} failed")
    print("created:", json.dumps(created))
    sys.exit(code)


SESSION = os.path.expanduser("~/f01/demo_api_session.json")


def login():
    """Reuse the saved session (refresh it if the access token expired); sign in only when neither works.
    Repeated sign-ins trip the workspace's sign-in throttle, so scripts must not sign in on every run."""
    if os.path.exists(SESSION):
        cookies.update(json.load(open(SESSION)))
        if call("GET", "/auth/me")[0] == 200 or (call("POST", "/auth/refresh", {})[0] == 200 and call("GET", "/auth/me")[0] == 200):
            json.dump(cookies, open(SESSION, "w")); os.chmod(SESSION, 0o600)
            print("PASS session reused")
            return
        cookies.clear()
    c = json.load(open(os.path.expanduser("~/f01/demo_admin.json")))
    step("login", "POST", "/auth/login", {"email": c["email"], "password": c["password"]})
    json.dump(cookies, open(SESSION, "w")); os.chmod(SESSION, 0o600)


def new_load(ref, currency, rate, customer_rate, origin, dest, commodity):
    d = (datetime.now() + timedelta(days=1)).date().isoformat()
    body = {
        "broker_name_snapshot": "Coyote Logistics", "broker_load_reference": ref, "mode": "FTL", "equipment_type": "Dry Van",
        "trailer_type": "Dry Van", "trailer_size": "53", "commodity": commodity, "estimated_weight": 38000,
        "rate": rate, "customer_rate": customer_rate, "currency": currency, "miles": 410, "status": "draft",
        "stops": [
            {"stop_type": "PICKUP", "sequence": 1, "facility_name": origin[0], "street": origin[1], "city": origin[2],
             "state_or_province": origin[3], "postal_code": origin[4], "country": origin[5], "appointment_date": d},
            {"stop_type": "DELIVERY", "sequence": 2, "facility_name": dest[0], "street": dest[1], "city": dest[2],
             "state_or_province": dest[3], "postal_code": dest[4], "country": dest[5], "appointment_date": d},
        ],
    }
    load = step(f"create load {ref} ({currency or 'no currency'})", "POST", "/loads", body)
    created["loads"].append(load["id"])
    return step(f"mark ready {ref}", "POST", f"/loads/{load['id']}/mark-ready",
                {"expected_concurrency_version": load["concurrency_version"]})


def assign(trip_id, person, truck, trailer):
    return step(f"assign trip {trip_id}", "PUT", f"/trips/{trip_id}/assignment",
                {"person_id": person, "truck_id": truck, "trailer_id": trailer})


def new_trip(load_ids=()):
    t = step("create trip", "POST", "/trips", {"load_ids": list(load_ids)})
    created["trips"].append(t["id"])
    return t


TORONTO = ("Maple Leaf Foods Distribution", "6985 Financial Dr", "Mississauga", "ON", "L5N 0G3", "CA")
BUFFALO = ("Tops Markets DC", "6363 Walden Ave", "Buffalo", "NY", "14211", "US")
HAMILTON = ("Stelco Steel Yard", "386 Wilcox St", "Hamilton", "ON", "L8L 8K5", "CA")
ALBANY = ("Price Chopper DC", "501 Duanesburg Rd", "Albany", "NY", "12306", "US")

if __name__ == "__main__":
    c = json.load(open(os.path.expanduser("~/f01/demo_admin.json")))
    step("login", "POST", "/auth/login", {"email": c["email"], "password": c["password"]})
    stamp = datetime.now().strftime("%m%d%H%M")
    DRV_A, DRV_B, TRUCK_A, TRUCK_B, TRAILER = 133, 134, 11, 12, 1
    TERMINAL = 32

    # Flow 1: one Load, two Trips (yard handoff), currency USD kept end to end
    l1 = new_load(f"CYL-{stamp}01", "USD", "2600.00", "2300.00", TORONTO, BUFFALO, "Packaged groceries")
    check("load starts with currency USD", l1["currency"] == "USD")
    t1 = new_trip([l1["id"]])
    assign(t1["id"], DRV_A, TRUCK_A, TRAILER)
    step("trip 1 execution signal (start)", "POST", f"/trips/{t1['id']}/execution-signal", {"source": "dispatcher_manual"})
    step("accept custody", "POST", f"/trips/{t1['id']}/loads/{l1['id']}/accept-custody", {})
    step("yard handoff", "POST", f"/trips/{t1['id']}/loads/{l1['id']}/yard-handoff",
         {"terminal_id": TERMINAL, "placement": "on_trailer", "trailer_id": TRAILER})
    step("complete trip 1", "POST", f"/trips/{t1['id']}/complete", {})
    t2 = new_trip([l1["id"]])
    assign(t2["id"], DRV_B, TRUCK_B, TRAILER)
    step("trip 2 execution signal (start)", "POST", f"/trips/{t2['id']}/execution-signal", {"source": "dispatcher_manual"})
    step("take custody from yard", "POST", f"/trips/{t2['id']}/loads/{l1['id']}/take-custody", {})
    step("final delivery", "POST", f"/trips/{t2['id']}/loads/{l1['id']}/final-delivery", {})
    step("complete trip 2", "POST", f"/trips/{t2['id']}/complete", {})
    got = step("read load 1", "GET", f"/loads/{l1['id']}")
    check("currency still USD after both trips", got["currency"] == "USD", got.get("currency"))

    # Flow 2: two Loads on one Trip, one USD and one CAD
    la = new_load(f"CYL-{stamp}02", "CAD", "1500.00", "1300.00", HAMILTON, TORONTO, "Steel coil")
    lb = new_load(f"CYL-{stamp}03", "USD", "1900.00", "1700.00", TORONTO, ALBANY, "Frozen dough")
    t3 = new_trip([la["id"], lb["id"]])
    assign(t3["id"], DRV_A, TRUCK_A, TRAILER)
    step("trip 3 execution signal (start)", "POST", f"/trips/{t3['id']}/execution-signal", {"source": "dispatcher_manual"})
    for ld in (la, lb):
        step(f"accept custody load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/accept-custody", {})
        step(f"final delivery load {ld['id']}", "POST", f"/trips/{t3['id']}/loads/{ld['id']}/final-delivery", {})
    step("complete trip 3", "POST", f"/trips/{t3['id']}/complete", {})

    # Flow 3: future movement plan, then cancel it
    l4 = new_load(f"CYL-{stamp}04", None, "1100.00", "950.00", HAMILTON, BUFFALO, "Auto parts")
    check("load without currency created (never blocked)", l4["currency"] is None)
    plan = step("future movement plan", "POST", "/future-movement-plans",
                {"origin_kind": "manual", "pickup_terminal_id": TERMINAL, "lines": [{"load_id": l4["id"]}],
                 "planned_start_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()})
    created["plans"].append(plan["id"])
    step("cancel plan", "POST", f"/future-movement-plans/{plan['id']}/cancel", {"concurrency_version": plan["concurrency_version"]})

    # Flow 4: currency edit is audited, then Trip cancel and Load cancel
    cur = step("read load 4", "GET", f"/loads/{l4['id']}")
    step("set currency on load 4", "PATCH", f"/loads/{l4['id']}",
         {"expected_concurrency_version": cur["concurrency_version"], "currency": "CAD"})
    t5 = new_trip([l4["id"]])
    assign(t5["id"], DRV_B, TRUCK_B, TRAILER)
    step("cancel trip 5", "POST", f"/trips/{t5['id']}/cancel", {})
    cur = step("read load 4 after trip cancel", "GET", f"/loads/{l4['id']}")
    check("load back to unassigned after trip cancel", cur.get("active_trip_id") in (None, 0) and cur["status"] == "ready",
          f"{cur.get('status')} {cur.get('active_trip_id')}")
    step("cancel load 4", "POST", f"/loads/{l4['id']}/cancel",
         {"expected_concurrency_version": cur["concurrency_version"], "reason": "Broker withdrew the load before pickup"})
    finish(0)
