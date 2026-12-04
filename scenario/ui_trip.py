"""usage: ui_trip.py <trip id> [button ...]  - press buttons on the Trip screen in order, then show the screen.
A button given as 'select=Label' chooses that option in whichever dropdown has it."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: (print("dialog:", d.message[:200]), d.accept()))
    s.go(f"/trips/{sys.argv[1]}")
    p.wait_for_timeout(3500)
    for step in sys.argv[2:]:
        s.errors.clear()
        if step.startswith("select="):
            label = step[7:]
            for sel in p.locator("select:visible").all():
                if label in sel.locator("option").all_inner_texts():
                    sel.select_option(label=label)
                    break
        else:
            p.get_by_role("button", name=step, exact=True).first.click()
        p.wait_for_timeout(4500)
        s.shot(f"trip{sys.argv[1]}_" + step.replace(" ", "_").replace("=", "_")[:40])
        print("pressed", step, s.errors)
    b = p.inner_text("body")
    i = b.find("Trip workspace")
    print(" | ".join(l for l in b[i:].splitlines() if l.strip())[:300], "...")
    i = b.find("Member loads")
    print(" | ".join(l for l in b[i:].splitlines() if l.strip())[:1500])
    print("buttons:", [x.inner_text() + ("" if x.is_enabled() else " (off)") for x in p.locator("button:visible").all()][2:])
