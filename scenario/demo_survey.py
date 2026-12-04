"""Read-only look at demo's screens."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    for path in sys.argv[1:]:
        s.errors.clear()
        s.go(path)
        s.page.wait_for_timeout(3000)
        s.shot("survey" + path.replace("/", "_"))
        body = s.page.inner_text("body")
        body = body[body.find("Sign out") + 8:]
        print("=====", path, "\n", " | ".join(l for l in body.splitlines() if l.strip())[:1100])
        print("errors", s.errors)
