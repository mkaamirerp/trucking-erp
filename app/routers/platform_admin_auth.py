"""Platform admin sign-in for /platform (email + password, httpOnly session cookie)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform_admin import PlatformAdmin
from app.services.platform_admin_session import (
    COOKIE_NAME,
    COOKIE_PATH,
    SESSION_HOURS,
    admin_from_session_token,
    issue_session_token,
)
from app.utils.password import hash_password, verify_password
from app.utils.rate_limit import rate_limit_login_ip, rate_limit_login_tenant_email

router = APIRouter(prefix="/api/v1/platform/auth", tags=["platform-admin-auth"])

_GENERIC_ERROR = "Invalid email or password"
_DUMMY_HASH = hash_password("platform-admin-dummy-password")


class PlatformAdminLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=1024)


class PlatformAdminMeOut(BaseModel):
    id: int
    email: str
    is_super_admin: bool


def _me(admin: PlatformAdmin) -> PlatformAdminMeOut:
    return PlatformAdminMeOut(id=admin.id, email=admin.email, is_super_admin=bool(admin.is_super_admin))


@router.post("/login", response_model=PlatformAdminMeOut)
async def platform_admin_login(
    body: PlatformAdminLoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)
):
    email_norm = body.email.strip().lower()
    await rate_limit_login_ip(request)
    await rate_limit_login_tenant_email(request, 0, email_norm)

    admin = await db.scalar(select(PlatformAdmin).where(func.lower(PlatformAdmin.email) == email_norm))
    password_ok = verify_password(body.password, admin.password_hash if admin else _DUMMY_HASH)
    if admin is None or not password_ok or not admin.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_GENERIC_ERROR)

    admin.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    response.set_cookie(
        COOKIE_NAME,
        issue_session_token(admin),
        max_age=SESSION_HOURS * 3600,
        path=COOKIE_PATH,
        httponly=True,
        secure=True,
        samesite="strict",
    )
    return _me(admin)


@router.post("/logout")
async def platform_admin_logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict")
    return {"ok": True}


@router.get("/me", response_model=PlatformAdminMeOut)
async def platform_admin_me(request: Request, db: AsyncSession = Depends(get_db)):
    admin = await admin_from_session_token(db, request.cookies.get(COOKIE_NAME))
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return _me(admin)
