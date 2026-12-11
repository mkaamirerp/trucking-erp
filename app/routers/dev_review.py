"""TEMPORARY picture review page on Demo, signed-in tenant admin only (owner instruction
2026-12-10-universal-scanner-two-profiles in docs/dl/OWNER_INSTRUCTIONS.md, follow-up item 6: the pictures hold personal information).

Remove this file, its include in app/main.py and its SELF_SERVICE_ROUTES rows in app/authz/routes.py after the review.

Serves the files in <LOCAL_STORAGE_DIR>/_review (never in git): index.html and the pictures next to it.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from app.core.config import settings
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user

BASE = "/api/v1/dev-review"
_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}

router = APIRouter(prefix=BASE, tags=["dev-review (temporary)"])


def _demo_admin(request: Request, user: CurrentUser = Depends(get_current_user)) -> None:
    if getattr(request.state, "tenant_slug", None) != "demo":
        raise HTTPException(status_code=404, detail="Not found")
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin sign-in required")


def _file(name: str) -> FileResponse:
    root = (Path((settings.local_storage_dir or "").strip() or "/nonexistent") / "_review").resolve()
    target = (root / name).resolve()
    if target.parent != root or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target, headers=_HEADERS)


@router.get("/", dependencies=[Depends(_demo_admin)])
async def review_page() -> FileResponse:
    return _file("index.html")


@router.get("/{name}", dependencies=[Depends(_demo_admin)])
async def review_file(name: str) -> FileResponse:
    return _file(name)
