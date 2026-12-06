#!/usr/bin/env python3
"""Invite one applicant from the Review screen and complete the four application steps.  usage: ui_apply.py C|D
All details are specimen data; names say nothing about the role."""
import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen, URL

FIX = pathlib.Path.home() / "f01" / "fixtures"
D = {
    "C": dict(first="TEST-Daniel", last="Carter", email="daniel.carter@example.com", phone="4165550143", licence="C1234-56789-00514", sin="000000018",
              dob="1988-05-14", height="183", street="42 Maple Grove Ave", city="Brampton", postal="L6P 1X9", issued="2021-05-14", expires="2029-05-14",
              employer="Lakeshore Freight Lines", since="2019-03-04", until="2026-10-30", miles="610000", contact="Sarah Carter", relation="Spouse", contact_phone="9055550177",
              ref1="Mark Olsen", ref1_role="Dispatcher", ref1_phone="9055550112", ref2="Priya Nair", ref2_role="Safety coordinator", ref2_phone="9055550134"),
    "D": dict(first="TEST-Harpreet", last="Gill", email="harpreet.gill@example.com", phone="4165550168", licence="G4321-98765-80922", sin="000000026",
              dob="1985-09-22", height="178", street="17 Sandalwood Crescent", city="Mississauga", postal="L5M 3K2", issued="2022-09-22", expires="2030-09-22",
              employer="Great Lakes Carriers", since="2016-06-13", until="2026-11-13", miles="1250000", contact="Simran Gill", relation="Sibling", contact_phone="9055550188",
              ref1="Tom Becker", ref1_role="Fleet manager", ref1_phone="9055550156", ref2="Ana Souza", ref2_role="Dispatcher", ref2_phone="9055550191"),
}[sys.argv[1]]
who = sys.argv[1]


def stop(s, why):
    s.shot(f"{who}_stopped")
    print("STOPPED:", why, "\nerrors", s.errors[-8:], "\n", s.page.inner_text("body")[-700:])
    sys.exit(1)


with Screen() as s:
    p = s.page
    s.go("/operations/application-onboarding-review")
    p.get_by_role("button", name="Generate Link").first.click()
    p.wait_for_timeout(1000)
    p.locator("input[type=email]").last.fill(D["email"])
    p.locator("select").last.select_option("DRIVER")
    p.get_by_role("button", name=re.compile("Generate|Create|Send")).last.click()
    p.wait_for_timeout(6000)
    body = p.inner_text("body")
    link = re.search(r"https?://\S*token=[\w\-.]+", body + " " + " ".join(p.eval_on_selector_all("input", "e=>e.map(x=>x.value)")))
    if not link:
        stop(s, "no invite link")
    s.shot(f"{who}_01_invite")
    print("invited; link shown:", link.group(0).split("?")[0], "| email notice:", "could not be sent" if "could not be sent" in body else "sent or not stated")

with Screen() as s:
    p = s.page
    p.goto(URL + "/onboarding?" + link.group(0).split("?", 1)[1])
    p.wait_for_timeout(4000)
    s.errors.clear()
    # step 1: licence
    for side, label in (("FRONT", "Upload Front DL"), ("BACK", "Upload Back DL")):
        with p.expect_file_chooser() as fc:
            p.get_by_role("button", name=label).click()
        fc.value.set_files(str(FIX / f"driver{who}_CDL_{side}.jpg"))
        p.wait_for_timeout(12000)
    while p.get_by_role("button", name="Use This Photo").count():
        p.get_by_role("button", name="Use This Photo").first.click()
        p.wait_for_timeout(5000)
    sel = p.locator("select:visible")
    sel.nth(0).select_option(index=1)
    p.wait_for_timeout(500)
    sel.nth(1).select_option(label="Ontario")
    sel.nth(2).select_option(index=1)
    t = p.locator("input:visible:not([type=file])")
    for i, v in {0: D["licence"], 1: D["expires"], 2: D["issued"], 3: "A", 6: D["first"], 7: D["last"], 8: D["dob"], 9: D["height"] + " cm", 10: D["street"], 11: D["city"], 12: "ON", 13: D["postal"]}.items():
        t.nth(i).fill(v)
    s.shot(f"{who}_02_licence")
    p.get_by_role("button", name="CONTINUE").click()
    p.wait_for_timeout(5000)
    print("step 1 errors", s.errors)
    # step 2: personal
    if "PERSONAL INFORMATION" not in p.inner_text("body"):
        stop(s, "did not reach step 2")
    s.errors.clear()
    t = p.locator("input:visible:not([type=file])")
    sel = p.locator("select:visible")
    for i, v in {0: D["first"], 2: D["last"], 3: D["dob"], 4: D["sin"], 5: "Canadian", 6: D["height"], 7: D["email"], 8: D["phone"], 9: D["street"]}.items():
        t.nth(i).fill(v)
    sel.nth(0).select_option(index=1)
    if sel.nth(2).input_value() == "US":
        sel.nth(2).select_option(index=1)
    p.wait_for_timeout(500)
    t.nth(10).fill(D["city"])
    sel.nth(3).select_option(label="Ontario")
    for i, v in {11: D["postal"], 12: "2028-01-01", 13: D["miles"], 14: "Dry Van", 15: D["contact"], 16: D["relation"], 17: D["contact_phone"]}.items():
        t.nth(i).fill(v)
    for i, n in ((4, 3), (5, 1), (6, 1)):
        sel.nth(i).select_option(index=n)
    p.get_by_role("button", name="NEXT: WORK HISTORY").click()
    p.wait_for_timeout(6000)
    print("step 2 errors", s.errors)
    if "WORK HISTORY & REFERENCES" not in p.inner_text("body"):
        stop(s, "did not reach step 3")
    s.errors.clear()
    t = p.locator("input:visible:not([type=file])")
    for i, v in {0: D["employer"], 1: "Driver", 2: D["since"], 3: D["until"], 9: D["ref1"], 10: D["ref1_role"], 12: D["ref1_phone"], 15: D["ref2"], 16: D["ref2_role"], 18: D["ref2_phone"]}.items():
        t.nth(i).fill(v)
    p.get_by_role("button", name="NEXT: DOCUMENTS").click()
    p.wait_for_timeout(5000)
    print("step 3 errors", s.errors)
    if "REQUIRED DOCUMENTS" not in p.inner_text("body"):
        stop(s, "did not reach step 4")
    s.errors.clear()
    for i, k in enumerate(("medical", "mvr", "drugtest", "psp")):
        p.locator("input[type=file]").nth(i).set_input_files(str(FIX / f"{k}.pdf"))
        p.wait_for_timeout(4000)
    boxes = p.locator("input[type=checkbox]")
    for i in range(boxes.count()):
        boxes.nth(i).evaluate("e=>{ if(!e.checked) e.click() }")
    p.get_by_role("button", name="SUBMIT APPLICATION").click()
    p.wait_for_timeout(8000)
    s.shot(f"{who}_03_submitted")
    if "APPLICATION SUBMITTED" not in p.inner_text("body"):
        stop(s, "not submitted")
    print("step 4 errors", s.errors)
    print(" | ".join(p.inner_text("body").split("\n")[-6:]))
