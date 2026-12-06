"""usage: ui_pod.py <load number> <pod pdf name> [--view-only] - Load Workspace: attach the POD, then download it back."""
import hashlib, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from browser import Screen

load, name = sys.argv[1:3]
pdf = pathlib.Path(__file__).resolve().parent / "samples" / name
with Screen() as s:
    p = s.page
    s.go("/loads")
    p.wait_for_timeout(3000)
    p.get_by_text(load, exact=True).first.click()
    p.wait_for_timeout(5000)
    print("URL", p.url)
    panel = p.get_by_text("Proof of delivery").first
    panel.scroll_into_view_if_needed()
    if "--view-only" not in sys.argv:
        with p.expect_file_chooser() as fc:
            p.get_by_role("button", name="Upload POD").click()
        fc.value.set_files(str(pdf))
        p.wait_for_timeout(6000)
    with p.expect_download() as dl:
        p.get_by_role("button", name="Download").first.click()
    got = pathlib.Path(dl.value.path()).read_bytes()
    print("downloaded equals sample:", hashlib.sha256(got).hexdigest() == hashlib.sha256(pdf.read_bytes()).hexdigest())
    s.shot(f"pod_{load}")
    b = p.inner_text("body")
    i = b.upper().find("PROOF OF DELIVERY")
    print(b[i:i + 300].replace("\n", " | "))
    print("errors", s.errors)
