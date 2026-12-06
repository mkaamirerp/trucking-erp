"""usage: ui_look.py <path> [button to click ...]  - show a demo screen's text and controls."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

with Screen() as s:
    p = s.page
    s.go(sys.argv[1])
    p.wait_for_timeout(3000)
    for name in sys.argv[2:]:
        p.get_by_role("button", name=name).first.click()
        p.wait_for_timeout(3000)
    s.shot("look")
    b = p.inner_text("body")
    print(" | ".join(l for l in b[b.find("Sign out") + 8:].splitlines() if l.strip())[:1800])
    print(p.evaluate("""()=>[...document.querySelectorAll('input,select,textarea,button')].filter(e=>e.offsetParent||e.type=='file').map(e=>e.tagName[0]+':'+(e.type=='file'?'FILE '+e.accept:((e.labels&&e.labels[0]?.innerText)||e.placeholder||e.innerText||e.type)).replace(/\\n/g,' ').slice(0,45)).slice(2,70).join(' ; ')"""))
    print(s.errors)
