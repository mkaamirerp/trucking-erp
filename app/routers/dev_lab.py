"""TEMPORARY owner/Claude exchange page on Demo (owner instruction 2026-12-08-temp-results-page-on-demo).

Not a product feature. Remove this file, its include in app/main.py and its rows in app/authz/routes.py when the
owner says the experiments are over. Demo tenant admins only.

  GET  /api/v1/dev-lab/                     the page: Claude's results (newest first) and owner uploads
  GET  /api/v1/dev-lab/file/{area}/{path}   one file from results/ or uploads/
  POST /api/v1/dev-lab/upload               owner upload into uploads/ (kept under the original name, time-prefixed)

Files live in <LOCAL_STORAGE_DIR>/_devlab/{results,uploads}. Each results/<folder>/ may hold README.md (shown as
text first), images (shown inline, name order) and other files (listed as links).
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from app.core.config import settings
from app.dependencies.authz import require_tenant_admin

DEMO_SLUG = "demo"
AREAS = ("results", "uploads")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 9 * 1024 * 1024  # nginx client_max_body_size is 10m

router = APIRouter(prefix="/api/v1/dev-lab", tags=["dev-lab (temporary)"])


def _require_demo(request: Request) -> None:
    if getattr(request.state, "tenant_slug", None) != DEMO_SLUG:
        raise HTTPException(status_code=404, detail="Not found")


def _root() -> Path:
    base = (settings.local_storage_dir or "").strip()
    if not base:
        raise HTTPException(status_code=503, detail="LOCAL_STORAGE_DIR not set")
    root = Path(base) / "_devlab"
    for area in AREAS:
        (root / area).mkdir(parents=True, exist_ok=True)
    return root


def _safe(area: str, rel: str) -> Path:
    if area not in AREAS:
        raise HTTPException(status_code=404, detail="Not found")
    base = (_root() / area).resolve()
    target = (base / rel).resolve()
    if base not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return target


def _url(area: str, path: Path) -> str:
    rel = path.relative_to(_root() / area).as_posix()
    return f"/api/v1/dev-lab/file/{area}/{rel}"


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


_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Dev lab (temporary)</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1d2430}}
header{{background:#1d2430;color:#fff;padding:14px 22px}} header b{{font-size:18px}} header span{{opacity:.7;margin-left:10px}}
main{{max-width:1500px;margin:0 auto;padding:18px 22px}}
section{{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:16px 18px;margin-bottom:18px}}
h2{{margin:0 0 4px;font-size:17px}} .when{{color:#6b7380;font-size:13px;margin-bottom:10px}}
pre.notes{{background:#f7f8fa;border:1px solid #e4e7ec;border-radius:6px;padding:10px 12px;white-space:pre-wrap;font:13px/1.5 ui-monospace,monospace}}
figure{{margin:12px 0 18px}} figure img{{max-width:100%;border:1px solid #dde1e7;border-radius:4px;background:#fafafa}}
figcaption{{font-size:13px;color:#4b5563;margin-top:4px}} .muted{{color:#8a919c}}
form{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}} button{{padding:7px 16px;border-radius:6px;border:0;background:#2563eb;color:#fff;font-weight:600;cursor:pointer}}
</style></head><body>
<header><b>Dev lab</b><span>Temporary page on Demo for Claude's experiment results and your uploads. Not part of the product.</span></header>
<main>
<section><h2>Upload a file for Claude</h2>
<div class="when">Saved to the uploads folder on Demo storage (max 9 MB). Tell Claude the file name.</div>
<form method="post" action="/api/v1/dev-lab/upload" enctype="multipart/form-data">
<input type="file" name="file" required> <button type="submit">Upload</button></form>
{uploads}
</section>
{results}
</main></body></html>"""


@router.get("/", response_class=HTMLResponse, dependencies=[Depends(require_tenant_admin)])
async def dev_lab_page(request: Request) -> HTMLResponse:
    _require_demo(request)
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
    body = _PAGE.format(uploads=up_html, results="\n".join(blocks) or "<section><p class='muted'>No results yet.</p></section>")
    return HTMLResponse(body, headers={"Cache-Control": "no-store"})


@router.get("/file/{area}/{rel:path}", dependencies=[Depends(require_tenant_admin)])
async def dev_lab_file(request: Request, area: str, rel: str) -> FileResponse:
    _require_demo(request)
    return FileResponse(_safe(area, rel), headers={"Cache-Control": "no-store"})


@router.post("/upload", dependencies=[Depends(require_tenant_admin)])
async def dev_lab_upload(request: Request, file: UploadFile = File(...)) -> RedirectResponse:
    _require_demo(request)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 9 MB)")
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(file.filename or "upload").name).strip("._") or "upload"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    (_root() / "uploads" / f"{stamp}_{name}").write_bytes(data)
    return RedirectResponse("/api/v1/dev-lab/", status_code=303)
