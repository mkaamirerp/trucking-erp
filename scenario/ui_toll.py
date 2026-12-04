"""usage: ui_toll.py <date> <agency> <amount> <transponder> <plate> <state> <entry> <exit> - Tolls > Manual Entry. SAMPLE."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

values = sys.argv[1:9]
labels = ("Toll date", "Agency", "Amount", "Transponder", "Plate", "Plate state", "Entry location", "Exit location")
with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: (print("dialog:", d.message[:200]), d.accept()))
    s.go("/tolls/manual-entry")
    p.wait_for_timeout(3000)
    for label, value in zip(labels, values):
        p.get_by_label(label, exact=True).first.fill(value)
    p.get_by_label("Notes").first.fill("SAMPLE - Foundation Scenario 01 test toll")
    s.errors.clear()
    for button in ("Create draft", "Validate", "Process"):
        p.get_by_role("button", name=button, exact=True).click()
        p.wait_for_timeout(4000)
        print("pressed", button, s.errors)
    s.shot(f"toll_{values[4]}_{values[2]}")
    b = p.inner_text("body")
    print(" | ".join(l for l in b[b.find("Create draft"):].splitlines() if l.strip())[:600])
