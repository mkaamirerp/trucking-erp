"""Sign in to demo through the login screen. Credentials: ~/f01/demo_admin.json (never in Git, never printed)."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen, STATE

c = json.loads((pathlib.Path.home() / "f01" / "demo_admin.json").read_text())
STATE.unlink(missing_ok=True)
with Screen() as s:
    s.go("/login")
    s.page.fill("input[type=email]", c["email"])
    s.page.fill("input[type=password]", c["password"])
    s.page.click("button[type=submit]")
    s.page.wait_for_timeout(5000)
    s.shot("00_login")
    print("URL", s.page.url)
    print(s.page.inner_text("body")[:900])
    print("errors", s.errors)
