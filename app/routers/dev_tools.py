"""
Temporary dev-only diagnostics router. Password-protected via cookie.
No RBAC, no DB. Will be removed later.
"""
import os
import time
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr

from app.core.config import settings
from app.utils.email import send_test_email
from app.tools.dev_tools_auth import (
    COOKIE_NAME,
    verify_tools_password,
    make_cookie_value,
    require_tools_unlocked,
)

router = APIRouter(prefix="/api/v1/tools", tags=["Dev Tools"])

MAX_FAILURES = 8
FAILURE_WINDOW_SECONDS = 900
_failures: list[float] = []  # times of recent wrong passwords (all callers share the limit)


class UnlockBody(BaseModel):
    password: str


class SendTestEmailBody(BaseModel):
    to: EmailStr


@router.post("/send-test-email")
async def send_test_email_endpoint(request: Request, body: SendTestEmailBody):
    """Send a test email to verify SMTP/Mailpit. Requires tools unlock."""
    if not settings.allows_tenant_resolution_shortcuts():
        raise HTTPException(status_code=404, detail="Not Found")
    require_tools_unlocked(request)
    await send_test_email(to=body.to)
    return {"ok": True, "message": f"Test email sent to {body.to}"}


@router.post("/unlock")
async def unlock(body: UnlockBody, response: Response):
    now = time.monotonic()
    _failures[:] = [t for t in _failures if now - t < FAILURE_WINDOW_SECONDS]
    if len(_failures) >= MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many wrong passwords. Try again in 15 minutes.")
    if not verify_tools_password(body.password):
        _failures.append(now)
        return {"ok": False}
    value = make_cookie_value()
    max_age = int(os.environ.get("TOOLS_DEV_MAX_AGE_SECONDS", "3600"))
    response.set_cookie(
        COOKIE_NAME,
        value,
        max_age=max_age,
        httponly=True,
        secure=bool(settings.secure_cookies),
        samesite=settings.jwt_same_site or "lax",
        path="/",
    )
    return {"ok": True}


@router.get("/ping")
async def ping(request: Request):
    require_tools_unlocked(request)
    return {"ok": True}
