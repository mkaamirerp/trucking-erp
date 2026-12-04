"""usage: ui_fuel.py <date> <unit> <product> <amount> <currency> - Fuel > Manual Entry > Process. SAMPLE values."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

date, unit, product, amount, currency = sys.argv[1:6]
with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: (print("dialog:", d.message[:200]), d.accept()))
    s.go("/fuel")
    p.wait_for_timeout(3000)
    p.get_by_role("button", name="Manual Entry").click()
    p.get_by_role("button", name="Enter manually").click()
    p.wait_for_timeout(2000)
    for label, value in (("Transaction date", date), ("Unit number", unit), ("Product", product), ("Final amount", amount)):
        p.get_by_label(label).first.fill(value)
    p.get_by_label("Currency").first.select_option(currency)
    s.errors.clear()
    p.get_by_role("button", name="Process", exact=True).click()
    p.wait_for_timeout(7000)
    s.shot(f"fuel_{unit}")
    b = p.inner_text("body")
    print(" | ".join(l for l in b[b.find("Sign out") + 8:].splitlines() if l.strip())[:900])
    print("errors", s.errors)
