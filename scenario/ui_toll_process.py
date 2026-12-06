"""usage: ui_toll_process.py <agency text> - open an existing manual Toll draft and Process it."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    p.on("dialog", lambda d: d.accept())
    s.go("/tolls/manual-entry")
    p.wait_for_timeout(3000)
    p.locator("tr").filter(has_text=sys.argv[1]).locator("button").first.click()
    p.wait_for_timeout(3000)
    s.errors.clear()
    p.get_by_role("button", name="Validate", exact=True).click()
    p.wait_for_timeout(4000)
    p.get_by_role("button", name="Process", exact=True).click()
    p.wait_for_timeout(5000)
    s.shot("toll_processed_" + sys.argv[1].split()[0])
    b = p.inner_text("body")
    print(" | ".join(l for l in b[b.find("Create draft"):].splitlines() if l.strip())[:500])
    print("errors", s.errors)
