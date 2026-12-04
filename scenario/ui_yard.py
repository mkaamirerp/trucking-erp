"""Add the Toronto yard through the Fleet screen. TEST address."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    s.go("/fleet")
    p.wait_for_timeout(3000)
    if "TEST Toronto Yard" not in p.inner_text("body"):
        s.errors.clear()
        p.get_by_role("button", name="+ Add yard").click()
        for label, value in (("Yard name", "TEST Toronto Yard"), ("Street", "1 Yard Road"), ("City", "Toronto"),
                             ("Province / state", "ON"), ("Postal code", "M9W 1A1"), ("Country (2 letters)", "CA")):
            p.get_by_label(label).fill(value)
        p.get_by_role("button", name="Save yard").click()
        p.wait_for_timeout(5000)
    s.shot("yard")
    b = p.inner_text("body")
    i = b.find("Yards")
    print(b[i:i + 120].replace("\n", " | "), s.errors)
    s.go("/loads")
    p.wait_for_timeout(3000)
    b = p.inner_text("body")
    print(b[b.find("LOAD #"):][:600])
    print({a.inner_text(): a.get_attribute("href") for a in p.locator("a[href^='/loads/']").all()})
