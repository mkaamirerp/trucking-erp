"""usage: ui_load.py <sample pdf name> [--create]  - upload and parse on the New load screen; create only with --create."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

pdf = pathlib.Path(__file__).resolve().parent / "samples" / sys.argv[1]
with Screen() as s:
    p = s.page
    s.go("/loads/new")
    p.wait_for_timeout(3000)
    with p.expect_file_chooser() as fc:
        p.get_by_role("button", name="Upload & parse PDF").click()
    fc.value.set_files(str(pdf))
    p.wait_for_timeout(45000)
    s.shot("parsed_" + pdf.stem)
    values = p.evaluate("""()=>[...document.querySelectorAll('input:not([type=file]),select,textarea')].filter(e=>e.offsetParent).map(e=>e.tagName=='SELECT'?e.options[e.selectedIndex]?.text:e.value)""")
    print("fields:", [v for v in values if v])
    body = p.inner_text("body")
    i = body.find("Create load")
    print("by Create button:", body[i:i + 250].replace("\n", " | "))
    print("errors", s.errors)
    if "--create" in sys.argv:
        rate = sys.argv[sys.argv.index("--create") + 1]  # customer rate, typed by the person (PLACEHOLDER)
        p.get_by_text("Customer rate").first.locator("xpath=following::input[1]").fill(rate)
        s.errors.clear()
        p.get_by_role("button", name="Create load").click()
        p.wait_for_timeout(8000)
        s.shot("created_" + pdf.stem)
        print("URL", p.url)
        b = p.inner_text("body")
        print(" | ".join(l for l in b[b.find("Sign out") + 8:].splitlines() if l.strip())[:600])
        print("errors", s.errors)
