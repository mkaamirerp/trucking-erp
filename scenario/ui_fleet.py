"""Create the two trucks and two trailers through the Fleet screen. TEST specimen details."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

ASSETS = [
    ("Truck", "Company", dict(unit="TEST-101", vin="1FUJGLDR9CSBM4101", year="2022", make="Freightliner", plate="TEST101")),
    ("Truck", "Owner Operator", dict(unit="TEST-201", vin="1XKYD49X0EJ384201", year="2021", make="Kenworth", plate="TEST201")),
    ("Trailer", "Company", dict(unit="TEST-T01", vin="1UYVS2538CM284301", year="2022", make="Utility", plate="TESTT01")),
    ("Trailer", "Company", dict(unit="TEST-T02", vin="1UYVS2538CM284302", year="2022", make="Utility", plate="TESTT02")),
]


def field(p, label):
    return p.get_by_text(f"{label} *", exact=True).last.locator("xpath=following::*[self::input or self::select][1]")


with Screen() as s:
    p = s.page
    s.go("/fleet")
    for kind, ownership, a in ASSETS:
        s.errors.clear()
        p.get_by_role("button", name=f"{kind}s (").click()
        p.wait_for_timeout(1500)
        if a["unit"] in p.inner_text("body"):
            print(a["unit"], "already there")
            continue
        p.get_by_role("button", name=f"+ Add {kind}").first.click()
        p.wait_for_timeout(2000)
        field(p, "Ownership type").select_option(label=ownership)
        p.wait_for_timeout(1500)
        if ownership == "Owner Operator":
            for sel in p.locator("select:visible").all():
                hit = [o for o in sel.locator("option").all_inner_texts() if "TEST-Blair" in o]
                if hit:
                    sel.select_option(label=hit[0])
                    print("owner chosen:", hit[0])
        for label, key in (("Unit #", "unit"), ("VIN", "vin"), ("Year", "year"), ("Make", "make"), ("Plate #", "plate")):
            field(p, label).fill(a[key])
        field(p, "Plate Region").fill("ON")
        p.get_by_role("button", name=f"Add {kind}", exact=True).last.click()
        p.wait_for_timeout(5000)
        s.shot(f"fleet_{a['unit']}")
        done = p.get_by_role("button", name="Cancel").count() == 0
        print(kind, a["unit"], ownership, "saved" if done else "NOT saved", s.errors)
        if not done:
            print(p.inner_text("body")[-900:])
            break
    s.go("/fleet")
    p.wait_for_timeout(2000)
    body = p.inner_text("body")
    print(body[body.find("Trucks ("):][:600])
