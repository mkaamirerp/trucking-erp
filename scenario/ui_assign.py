"""usage: ui_assign.py <load number> <driver name> <truck> <trailer>  - assign on the Dashboard queue."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

load, driver, truck, trailer = sys.argv[1:5]
with Screen() as s:
    p = s.page
    s.go("/dashboard")
    p.wait_for_timeout(3000)
    row = p.locator("li,div").filter(has_text=load).filter(has=p.get_by_role("button", name="Assign & create trip")).last
    row.get_by_role("button", name="Assign & create trip").click()
    p.wait_for_timeout(3000)
    selects = p.locator("select:visible")
    for i, value in enumerate((driver, truck, trailer)):
        selects.nth(i).select_option(label=value)
        p.wait_for_timeout(2500)
    print("selected", [s_.evaluate("e=>e.options[e.selectedIndex].text+' of '+[...e.options].map(o=>o.text+(o.disabled?'(off)':'')).join(',')") for s_ in selects.all()][:3])
    for _ in ():
        pass
    s.errors.clear()
    p.get_by_role("button", name="Assign & Create Trip", exact=True).click()
    p.wait_for_timeout(7000)
    s.shot(f"assigned_{load}_{truck}")
    print("errors", s.errors)
    s.go("/trips")
    p.wait_for_timeout(3000)
    b = p.inner_text("body")
    print(b[b.find("TRIP\t"):][:700])
    print([a.get_attribute("href") for a in p.locator("a[href^='/trips/']").all()])
