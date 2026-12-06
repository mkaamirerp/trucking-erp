"""Drive the real TruckERP web screens of the DEMO workspace in a headless browser."""
import os, pathlib
from playwright.sync_api import sync_playwright

URL = "https://demo.truckerp.me"
EVIDENCE = pathlib.Path.home() / "f01" / "demo_evidence"
STATE = pathlib.Path.home() / "f01" / "demo_browser_state.json"


class Screen:
    def __enter__(self):
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(args=["--host-resolver-rules=MAP demo.truckerp.me 127.0.0.1, MAP * ~NOTFOUND"])
        self.ctx = self.b.new_context(ignore_https_errors=True, viewport={"width": 1400, "height": 900},
                                      storage_state=str(STATE) if STATE.exists() else None)
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(20000)
        self.errors: list[str] = []
        self.page.on("response", lambda r: r.status >= 400 and "/api/" in r.url and self.errors.append(
            f"{r.status} {r.request.method} {r.url.split('/api/v1')[-1][:90]}"))
        self.page.on("pageerror", lambda e: self.errors.append(f"JS {str(e)[:200]}"))
        return self

    def __exit__(self, *a):
        self.ctx.storage_state(path=str(STATE))
        os.chmod(STATE, 0o600)
        self.b.close()
        self.p.stop()

    def go(self, path):
        self.page.goto(URL + path)
        self.page.wait_for_load_state("networkidle")

    def shot(self, name):
        EVIDENCE.mkdir(exist_ok=True)
        self.page.screenshot(path=str(EVIDENCE / f"{name}.png"), full_page=True)

    def describe(self):
        """Visible text and form controls, for working out the next action."""
        print("URL", self.page.url.replace(URL, ""))
        print(self.page.inner_text("body")[:1500])
        print("--controls")
        print(self.page.evaluate("""() => [...document.querySelectorAll('input,select,textarea,button,a[href]')]
          .filter(e => e.offsetParent).map(e => [e.tagName, e.type||'', e.name||e.id||'', (e.labels&&e.labels[0]?.innerText)||e.placeholder||e.innerText?.slice(0,40)||''].join('|').replace(/\\n/g,' ')).slice(0,60).join('\\n')"""))
        if self.errors:
            print("--errors", self.errors[-6:])
