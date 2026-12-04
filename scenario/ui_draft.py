"""usage: ui_draft.py <draft id>  - open a saved Load draft and press Create load, editing nothing."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    s.go(f"/loads/draft/{sys.argv[1]}")
    p.wait_for_timeout(5000)
    countries = p.evaluate("""()=>[...document.querySelectorAll('input')].map(e=>e.value).filter(v=>['Canada','USA','CA','US'].includes(v))""")
    print("country fields as saved:", countries)
    if len(sys.argv) > 2:  # typed by the person, PLACEHOLDER value
        p.get_by_text("Customer rate").first.locator("xpath=following::input[1]").fill(sys.argv[2])
    s.errors.clear()
    p.get_by_role("button", name="Create load").click()
    p.wait_for_timeout(9000)
    s.shot("draft_created")
    print("URL", p.url, "errors", s.errors)
    b = p.inner_text("body")
    print(" | ".join(l for l in b[b.find("Sign out") + 8:].splitlines() if l.strip())[:700])
