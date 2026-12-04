"""usage: ui_press.py <trip number> <step> ... - on the Dispatch screen, after expanding the member Load.
step: a button name, or 'select=Option label'."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

trip, *steps = sys.argv[1:]
with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: (print("dialog:", d.message[:300]), d.accept()))
    s.go("/trips/container")
    p.wait_for_timeout(3500)
    p.get_by_text(trip).first.click()
    p.wait_for_timeout(4000)
    if p.get_by_text("▶").count():
        p.get_by_text("▶").first.click()
        p.wait_for_timeout(5000)
    for n, step in enumerate(steps):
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
        print("pressed", step, s.errors)
        s.shot(f"press_{trip}_{n}_" + step.replace(" ", "_").replace("=", "_")[:40])
    b = p.inner_text("body")
    i = b.find("Confirm equipment")
    print(" | ".join(l for l in b[max(i - 200, 0):b.find("STOPS")].splitlines() if l.strip())[:2200])
    print("buttons:", [x.inner_text().replace("\n", " ")[:30] + ("" if x.is_enabled() else " (off)") for x in p.locator("button:visible").all()][8:])
