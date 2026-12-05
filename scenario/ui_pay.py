"""Miles and hours on each Trip, clear both PODs, create a draft pay run, print it.
usage: ui_pay.py <trip id 1> <trip id 2> <trip id 3> <trip id 4>.  DEMO SAMPLE figures."""
import datetime, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

t1, t2, t3, t4 = sys.argv[1:5]
NOTE = "Scenario 01 synthetic value, not measured"
TODAY = datetime.date.today().isoformat()
MILES = [(t2, "loaded", "Dec-26-0004", "550", "Toronto Yard", "Boston"),
         (t3, "empty", "Dec-26-0005", "170", "Boston", "Albany"),
         (t3, "loaded", "Dec-26-0005", "290", "Albany", "Toronto Yard")]
HOURS = [(t1, "08:00", "11:00"), (t4, "12:00", "14:00")]


def save(s, p, form, button):
    form.get_by_label("Where the figure came from").fill(NOTE)
    form.get_by_label("Demo sample").check()
    s.errors.clear()
    form.get_by_role("button", name=button).click()
    p.wait_for_timeout(3500)
    print(button, s.errors)
    assert not s.errors


with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: d.accept())
    for trip, movement, load, miles, origin, destination in MILES:
        s.go(f"/trips/{trip}"); p.wait_for_timeout(3500)
        form = p.get_by_role("form", name="Add miles")
        form.get_by_label("Movement").select_option(movement)
        form.get_by_label("Load", exact=True).select_option(label=load)
        for label, value in (("Miles", miles), ("From", origin), ("To", destination)):
            form.get_by_label(label, exact=True).fill(value)
        save(s, p, form, "Add miles")
    for trip, start, end in HOURS:
        s.go(f"/trips/{trip}"); p.wait_for_timeout(3500)
        form = p.get_by_role("form", name="Add hours")
        form.get_by_label("Started").fill(f"{TODAY}T{start}")
        form.get_by_label("Ended").fill(f"{TODAY}T{end}")
        save(s, p, form, "Add hours")
    for load in ("Dec-26-0004", "Dec-26-0005"):
        s.go("/loads"); p.wait_for_timeout(3000)
        p.get_by_text(load, exact=True).first.click(); p.wait_for_timeout(5000)
        s.errors.clear()
        p.get_by_role("button", name="Clear POD").first.click(); p.wait_for_timeout(3500)
        print("Clear POD", load, s.errors)
        assert not s.errors
    s.go("/payroll"); p.wait_for_timeout(3000)
    p.get_by_label("Period start").fill("2026-12-04")
    p.get_by_label("Period end").fill("2026-12-14")
    s.errors.clear()
    p.get_by_role("button", name="Create draft run").click(); p.wait_for_timeout(8000)
    s.shot("chain_payrun")
    body = p.inner_text("body")
    print(body[body.find("Sign out") + 8:])
    print("errors", s.errors)
