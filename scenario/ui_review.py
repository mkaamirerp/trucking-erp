#!/usr/bin/env python3
"""Admin review, setup and approval of one application through the screens.  usage: ui_review.py <application id> A|B
Pay rates are TEST PLACEHOLDERS, not the owner's terms."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

app_id, who = sys.argv[1], sys.argv[2]
company = who == "A"
with Screen() as s:
    p = s.page
    s.go(f"/operations/application-onboarding-review/{app_id}")
    p.wait_for_timeout(3000)
    while p.get_by_role("button", name="MARK ACCEPTED").count():
        n = p.get_by_role("button", name="MARK ACCEPTED").count()
        p.get_by_role("button", name="MARK ACCEPTED").first.click()
        p.wait_for_timeout(3000)
        if p.get_by_role("button", name="MARK ACCEPTED").count() == n:
            break
    p.get_by_role("button", name="Configure").click()
    p.wait_for_timeout(3000)
    s.errors.clear()
    p.get_by_label("Company driver" if company else "Owner-operator", exact=True).first.check()
    if not company:
        p.locator("input[name^=fuel-application]").first.check()  # first choice = Pump price (PLACEHOLDER term)
    p.get_by_role("button", name="Save", exact=True).nth(0).click()
    p.wait_for_timeout(3000)
    if not company:
        s.describe()
    p.locator("select:visible", has=p.locator("option", has_text="Long haul")).select_option(label="City / local" if company else "Long haul")
    for sel in p.locator("select:visible").all():
        truck_only = [o for o in sel.locator("option").all_inner_texts() if "truck only" in o.lower()]
        if truck_only:
            sel.select_option(label=truck_only[0])
    p.get_by_role("button", name="Save", exact=True).nth(1).click()
    p.wait_for_timeout(3000)
    model = p.locator("select:visible", has=p.locator("option", has_text="CPM (loaded / empty)"))
    model.select_option(label="Hourly" if company else "CPM (loaded / empty)")
    p.wait_for_timeout(800)
    if company:
        p.get_by_text("Hourly rate").locator("xpath=following::input[1]").fill("25.00")
    else:
        p.get_by_text("CPM loaded (").locator("xpath=following::input[1]").fill("1.50")
        p.get_by_text("CPM empty (").locator("xpath=following::input[1]").fill("1.20")
    p.locator("select:visible", has=p.locator("option", has_text="BIWEEKLY")).select_option(label="WEEKLY")
    p.get_by_role("button", name="Save compensation setup").click()
    p.wait_for_timeout(4000)
    s.shot(f"12_setup_{who}")
    print("setup errors:", s.errors)
    s.errors.clear()
    p.get_by_role("button", name="APPROVE").first.click()
    p.wait_for_timeout(3000)
    s.shot(f"13_approve_check_{who}")
    print(p.inner_text("body")[-500:])
    p.get_by_role("button", name="Approve", exact=True).last.click()
    p.wait_for_timeout(6000)
    s.shot(f"14_approved_{who}")
    print("approve errors:", s.errors)
    body = p.inner_text("body")
    print(" | ".join(line for line in body[body.find("Sign out") + 8:].splitlines() if line.strip())[:600])
