#!/usr/bin/env python3
"""Foundation Scenario 01, driven through the application's own API in the isolated environment.

    tools/foundation_env.sh reset && python3 scenario/scenario_01.py

All names, numbers, documents and rates here are TEST PLACEHOLDERS, not the owner's terms.
"""
import json, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from client import Client  # noqa: E402

A = "/api/v1/application-onboarding"
FIX = pathlib.Path.home() / "f01" / "fixtures"
results: list[tuple[str, str, str]] = []


def step(name, client, method, path, body=None, files=None):
    status, out = client.call(method, path, body, files)
    good = status < 300
    note = "" if good else json.dumps(out, default=str)[:300]
    results.append(("OK" if good else f"FAIL {status}", name, note))
    print(results[-1][0], name, note)
    return out if good else None


def licence_images(key, name, number):
    FIX.mkdir(exist_ok=True)
    code = (f"import sys; sys.path.insert(0,'/s'); from make_fixtures import licence\n"
            f"for s in ('CDL_FRONT','CDL_BACK'): open('/o/{key}_'+s+'.jpg','wb').write(licence(s,{name!r},{number!r}))")
    subprocess.run(["docker", "run", "--rm", "-v", f"{HERE}:/s:ro", "-v", f"{FIX}:/o", "-u", "0", "--entrypoint", "python",
                    "trucking_erp-truckerp-api:latest", "-c", code], check=True)
    return {s: (FIX / f"{key}_{s}.jpg").read_bytes() for s in ("CDL_FRONT", "CDL_BACK")}


def onboard(adm, d):
    who = d["key"]
    inv = step(f"{who} invite", adm, "POST", "/api/v1/admin/onboarding/invite-link", {"email": d["email"], "application_type": "DRIVER"})
    q, app_id, ap = f"?token={inv['token']}", inv["application_id"], Client(login=False)
    images = licence_images(who, f"{d['first']} {d['last']}".upper(), d["licence"])
    for side, img in images.items():
        step(f"{who} licence upload {side}", ap, "POST", A + "/applicant/application/dl-upload" + q, {"doc_type": side}, {"file": (side + ".jpg", img, "image/jpeg")})
        step(f"{who} licence confirm {side}", ap, "POST", A + "/applicant/application/dl-confirm" + q, {"doc_type": side, "rotate_cw_deg": "0"}, {"_": ("x.txt", b"", "text/plain")})
    step(f"{who} application details", ap, "PUT", A + "/applicant/application" + q, {
        "first_name": d["first"], "last_name": d["last"], "email": d["email"], "phone": d["phone"], "address_street": "1 Test Road", "address_city": "Toronto",
        "address_region": "ON", "address_postal": "M5V 2T6", "address_country": "CA", "driver_license_number": d["licence"],
        "license_region": "ON", "license_expiry": "2029-12-31"})
    step(f"{who} submit application", ap, "POST", A + "/applicant/application/intake" + q, {"submit": True, "intake_payload": {
        "sin": d["sin"], "date_of_birth": "1990-05-05", "agree_info_accurate": True, "agree_background_check": True, "agree_dot_compliance": True}})
    base = f"{A}/applications/{app_id}"
    step(f"{who} start review", adm, "POST", base + "/mark-admin-review-engaged")
    step(f"{who} employment type", adm, "PUT", base + "/setup-employment", d["employment"])
    step(f"{who} driver setup", adm, "PUT", base + "/setup-work-details", d["work"])
    step(f"{who} pay terms (PLACEHOLDER)", adm, "PUT", base + "/compensation-setup", d["pay"])
    check = step(f"{who} approve check", adm, "GET", base + "/approve-check")
    if check and not check["ready"]:
        for item in check["items"]:
            print("      ", item["level"], item["code"], item["message"])
    step(f"{who} approve", adm, "POST", base + "/approve")
    return step(f"{who} application after approve", adm, "GET", base)


DRIVERS = [
    {"key": "driverA", "first": "TEST-Alex", "last": "CityDriver", "email": "driver.a@foundation.example.com", "phone": "+14165550101",
     "licence": "TEST-A1234-56789", "sin": "046454286",
     "employment": {"employment_relationship_type": "company_driver"},
     "work": {"employment_relationship_type": "company_driver", "driver_operating_subtype": "city_local", "equipment_contribution_type": "company_equipment"},
     "pay": {"gross_calc_type": "HOURLY", "hourly_rate": "25.00", "settlement_frequency": "WEEKLY"}},
    {"key": "driverB", "first": "TEST-Blair", "last": "OwnerOperator", "email": "driver.b@foundation.example.com", "phone": "+14165550102",
     "licence": "TEST-B1234-56789", "sin": "130692544",
     "employment": {"employment_relationship_type": "owner_operator", "oo_fuel_pricing": {"pricing_mode": "NO_DISCOUNT"}},
     "work": {"employment_relationship_type": "owner_operator", "driver_operating_subtype": "long_haul", "provides_own_truck": True, "equipment_contribution_type": "driver_truck_only"},
     "pay": {"gross_calc_type": "CPM", "cpm_loaded": "1.50", "cpm_empty": "1.20", "settlement_frequency": "WEEKLY"}},
]


def main():
    adm = Client()
    for d in DRIVERS:
        onboard(adm, d)
    print("\nFAILED STEPS:", sum(1 for r in results if r[0] != "OK"), "of", len(results))


if __name__ == "__main__":
    main()
