"""usage: ui_dispatch.py <trip number> [button ...]  - open a Trip on the Dispatch screen and press buttons."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: d.accept())
    s.go("/trips/container")
    p.wait_for_timeout(3500)
    p.get_by_text(sys.argv[1]).first.click()
    p.wait_for_timeout(4000)
    for step in sys.argv[2:]:
        s.errors.clear()
        p.get_by_role("button", name=step).first.click()
        p.wait_for_timeout(4500)
        print("pressed", step, s.errors)
    s.shot(f"dispatch_{sys.argv[1]}_{len(sys.argv)}")
    b = p.inner_text("body")
    i = max(b.find("COMMS") - 1800, 0)
    print(" | ".join(l for l in b[i:b.find("COMMS")].splitlines() if l.strip()))
    print("buttons:", [x.inner_text().replace("\n", " ")[:30] + ("" if x.is_enabled() else " (off)") for x in p.locator("button:visible").all()][2:])
