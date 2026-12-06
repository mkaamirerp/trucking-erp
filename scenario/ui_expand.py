"""usage: ui_expand.py <trip number> - expand the member Load on the Dispatch screen."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    s.go("/trips/container")
    p.wait_for_timeout(3500)
    p.get_by_text(sys.argv[1]).first.click()
    p.wait_for_timeout(4000)
    p.get_by_text("▶").first.click()
    p.wait_for_timeout(6000)
    s.shot(f"expanded_{sys.argv[1]}")
    b = p.inner_text("body")
    i = b.find("MEMBER LOADS")
    print(" | ".join(l for l in b[i:].splitlines() if l.strip())[:2500])
    print("buttons:", [x.inner_text().replace("\n", " ")[:30] + ("" if x.is_enabled() else " (off)") for x in p.locator("button:visible").all()][2:])
    print("errors", s.errors)
