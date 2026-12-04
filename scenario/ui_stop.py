"""usage: ui_stop.py <trip number> <stop city text> [button ...] - expand the Load and one stop, press buttons."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

trip, city, *steps = sys.argv[1:]
with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: (print("dialog:", d.message[:200]), d.accept()))
    s.go("/trips/container")
    p.wait_for_timeout(3500)
    p.get_by_text(trip).first.click()
    p.wait_for_timeout(4000)
    p.get_by_text("▶").first.click()
    p.wait_for_timeout(5000)
    p.get_by_text(city, exact=True).last.click()
    p.wait_for_timeout(3000)
    for step in steps:
        s.errors.clear()
        p.get_by_role("button", name=step, exact=True).first.click()
        p.wait_for_timeout(4500)
        print("pressed", step, s.errors)
    s.shot(f"stop_{trip}_{city}_{len(steps)}".replace(" ", "_").replace(",", ""))
    b = p.inner_text("body")
    i = b.find("STOPS")
    print(" | ".join(l for l in b[i:b.find("FUTURE OPERATIONS")].splitlines() if l.strip())[:1500])
    print("buttons:", [x.inner_text().replace("\n", " ")[:30] + ("" if x.is_enabled() else " (off)") for x in p.locator("button:visible").all()][2:])
    print("errors", s.errors)
