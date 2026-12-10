"""TEMPORARY owner/Claude exchange page on Demo (owner instructions 2026-12-08-temp-results-page-on-demo and
2026-12-08-dev-lab-no-signin).

Not a product feature. Remove this file, its include in app/main.py, its PUBLIC_ROUTES rows in app/authz/routes.py
and its row in tests/test_authz_route_inventory.py when the owner says the experiments are over.

No Demo sign-in. Access is the owner's access code, kept in <LOCAL_STORAGE_DIR>/_devlab/.code (never in git).
A correct code sets an HttpOnly cookie scoped to /api/v1/dev-lab only; it grants nothing else in the app.
Wrong codes are limited per client address. Any host other than Demo answers 404.

  GET  /api/v1/dev-lab/                     code form, or the page: Claude's results (newest first) and owner uploads
  POST /api/v1/dev-lab/enter                check the code, set the cookie
  GET  /api/v1/dev-lab/file/{area}/{path}   one file from results/ or uploads/
  POST /api/v1/dev-lab/upload               owner upload into uploads/ (original name, time-prefixed)

Files live in <LOCAL_STORAGE_DIR>/_devlab/{results,uploads}. Each results/<folder>/ may hold README.md (shown as
text first), images (shown inline, name order) and other files (listed as links).
"""
from __future__ import annotations

import hashlib
import hmac
import html
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from app.core.upload_gate import DOCUMENT_MESSAGE, sniff
from app.core.config import settings

DEMO_SLUG = "demo"
AREAS = ("results", "uploads")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 9 * 1024 * 1024  # nginx client_max_body_size is 10m
BASE = "/api/v1/dev-lab"
COOKIE = "devlab"
COOKIE_MAX_AGE = 30 * 24 * 3600
FAIL_LIMIT = 8  # wrong codes per client address per window
FAIL_WINDOW_S = 15 * 60
_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}
_failures: dict[str, list[float]] = {}

router = APIRouter(prefix=BASE, tags=["dev-lab (temporary)"])


def _root() -> Path:
    base = (settings.local_storage_dir or "").strip()
    if not base:
        raise HTTPException(status_code=503, detail="LOCAL_STORAGE_DIR not set")
    root = Path(base) / "_devlab"
    for area in AREAS:
        (root / area).mkdir(parents=True, exist_ok=True)
    return root


def _secret(name: str) -> str:
    path = _root() / name
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Dev lab not configured")
    return path.read_text().strip()


def _cookie_value() -> str:
    # Changes when the code or the salt file changes, which signs everybody out.
    salt = _root() / ".salt"
    if not salt.is_file():
        salt.write_text(secrets.token_urlsafe(32))
        salt.chmod(0o600)
    return hmac.new(salt.read_text().strip().encode(), _secret(".code").encode(), hashlib.sha256).hexdigest()


def _demo_only(request: Request) -> None:
    if getattr(request.state, "tenant_slug", None) != DEMO_SLUG:
        raise HTTPException(status_code=404, detail="Not found")


def _has_access(request: Request) -> bool:
    got = request.cookies.get(COOKIE) or ""
    return bool(got) and hmac.compare_digest(got.encode(), _cookie_value().encode())


def _require_access(request: Request) -> None:
    _demo_only(request)
    if not _has_access(request):
        raise HTTPException(status_code=404, detail="Not found")


def _client(request: Request) -> str:
    return (request.headers.get("x-real-ip") or (request.client.host if request.client else "") or "?").strip()


def _safe(area: str, rel: str) -> Path:
    if area not in AREAS:
        raise HTTPException(status_code=404, detail="Not found")
    base = (_root() / area).resolve()
    target = (base / rel).resolve()
    if base not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return target


def _url(area: str, path: Path) -> str:
    return f"{BASE}/file/{area}/{path.relative_to(_root() / area).as_posix()}"


def _files_block(area: str, folder: Path) -> str:
    parts: list[str] = []
    readme = folder / "README.md"
    if readme.is_file():
        parts.append(f"<pre class='notes'>{html.escape(readme.read_text(errors='replace'))}</pre>")
    for f in sorted(p for p in folder.iterdir() if p.is_file() and p.name != "README.md"):
        u = html.escape(_url(area, f))
        name = html.escape(f.name)
        if f.suffix.lower() in IMAGE_EXT:
            parts.append(f"<figure><a href='{u}' target='_blank'><img src='{u}' loading='lazy'></a><figcaption>{name}</figcaption></figure>")
        else:
            parts.append(f"<p class='file'><a href='{u}' target='_blank'>{name}</a></p>")
    return "\n".join(parts) or "<p class='muted'>Empty.</p>"


_SHELL = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>Dev lab (temporary)</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1d2430}}
header{{background:#1d2430;color:#fff;padding:14px 22px}} header b{{font-size:18px}} header span{{opacity:.7;margin-left:10px}}
main{{max-width:1500px;margin:0 auto;padding:18px 22px}}
section{{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:16px 18px;margin-bottom:18px}}
h2{{margin:0 0 4px;font-size:17px}} .when{{color:#6b7380;font-size:13px;margin-bottom:10px}}
pre.notes{{background:#f7f8fa;border:1px solid #e4e7ec;border-radius:6px;padding:10px 12px;white-space:pre-wrap;font:13px/1.5 ui-monospace,monospace}}
figure{{margin:12px 0 18px}} figure img{{max-width:100%;border:1px solid #dde1e7;border-radius:4px;background:#fafafa}}
figcaption{{font-size:13px;color:#4b5563;margin-top:4px}} .muted{{color:#8a919c}} .err{{color:#b42318;font-weight:600}}
form{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}} input[type=password]{{font-size:18px;padding:6px 10px;width:140px;letter-spacing:4px}}
button{{padding:7px 16px;border-radius:6px;border:0;background:#2563eb;color:#fff;font-weight:600;cursor:pointer}}
</style></head><body>
<header><b>Dev lab</b><span>Temporary page on Demo for Claude's experiment results and your uploads. Not part of the product.</span></header>
<main>{body}</main></body></html>"""


def _code_form(message: str = "") -> str:
    msg = f"<p class='err'>{html.escape(message)}</p>" if message else ""
    return _SHELL.format(body=f"""<section><h2>Enter the access code</h2>{msg}
<form method="post" action="{BASE}/enter"><input type="password" name="code" inputmode="numeric" autocomplete="off" autofocus required>
<button type="submit">Open</button></form></section>""")


@router.get("/", response_class=HTMLResponse)
async def dev_lab_page(request: Request) -> HTMLResponse:
    _demo_only(request)
    if not _has_access(request):
        return HTMLResponse(_code_form(), headers=_HEADERS)
    root = _root()
    folders = sorted((p for p in (root / "results").iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)
    blocks = []
    for d in folders:
        when = datetime.fromtimestamp(d.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        blocks.append(f"<section><h2>{html.escape(d.name)}</h2><div class='when'>{when}</div>{_files_block('results', d)}</section>")
    ups = sorted((p for p in (root / "uploads").iterdir() if p.is_file()), key=lambda p: p.name, reverse=True)
    up_html = "".join(
        f"<p class='file'><a href='{html.escape(_url('uploads', p))}' target='_blank'>{html.escape(p.name)}</a> "
        f"<span class='muted'>({p.stat().st_size // 1024} KB)</span></p>"
        for p in ups
    ) or "<p class='muted'>No uploads yet.</p>"
    body = f"""<section><h2>Upload a file for Claude</h2>
<div class="when">Saved to the uploads folder on Demo storage (max 9 MB). Tell Claude the file name.</div>
<form method="post" action="{BASE}/upload" enctype="multipart/form-data">
<input type="file" name="file" required> <button type="submit">Upload</button></form>
{up_html}</section>
{"".join(blocks) or "<section><p class='muted'>No results yet.</p></section>"}"""
    return HTMLResponse(_SHELL.format(body=body), headers=_HEADERS)


@router.post("/enter", response_class=HTMLResponse)
async def dev_lab_enter(request: Request, code: str = Form("")):
    _demo_only(request)
    who = _client(request)
    now = time.monotonic()
    recent = [t for t in _failures.get(who, []) if now - t < FAIL_WINDOW_S]
    if len(recent) >= FAIL_LIMIT:
        _failures[who] = recent
        return HTMLResponse(_code_form("Too many wrong codes. Try again in 15 minutes."), status_code=429, headers=_HEADERS)
    if not hmac.compare_digest(code.strip().encode(), _secret(".code").encode()):
        recent.append(now)
        _failures[who] = recent
        return HTMLResponse(_code_form("Wrong code."), status_code=403, headers=_HEADERS)
    _failures.pop(who, None)
    resp = RedirectResponse(f"{BASE}/", status_code=303)
    resp.set_cookie(COOKIE, _cookie_value(), max_age=COOKIE_MAX_AGE, path=BASE, secure=True, httponly=True, samesite="strict")
    return resp


@router.get("/file/{area}/{rel:path}")
async def dev_lab_file(request: Request, area: str, rel: str) -> FileResponse:
    _require_access(request)
    return FileResponse(_safe(area, rel), headers=_HEADERS)


@router.post("/upload")
async def dev_lab_upload(request: Request, file: UploadFile = File(...)) -> RedirectResponse:
    _require_access(request)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 9 MB)")
    if sniff(data) is None:
        raise HTTPException(status_code=422, detail=DOCUMENT_MESSAGE)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(file.filename or "upload").name).strip("._") or "upload"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    (_root() / "uploads" / f"{stamp}_{name}").write_bytes(data)
    return RedirectResponse(f"{BASE}/", status_code=303)
