"""Platform admin sign-in for /platform: password, then an emailed code every time, then an httpOnly session cookie."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform_admin import PlatformAdmin, PlatformAdminLoginChallenge
from app.services.login_password_abuse import LOGIN_PASSWORD_TURNSTILE_THRESHOLD
from app.services.platform_admin_login import (
    CODE_TTL_MINUTES,
    MAX_CODE_ATTEMPTS,
    RESEND_MAX_AGE_AFTER_EXPIRY,
    assert_turnstile_if_armed,
    check_code,
    clear_streak,
    issue_code,
    load_open_challenge,
    record_auth_event,
    record_password_failure,
)
from app.services.platform_admin_session import (
    COOKIE_NAME,
    COOKIE_PATH,
    SESSION_HOURS,
    admin_from_session_token,
    admin_session_from_token,
    end_all_sessions,
    issue_session_token,
)
from app.utils.password import hash_password, verify_password
from app.utils.rate_limit import (
    rate_limit_login_ip,
    rate_limit_login_step_up_issue,
    rate_limit_login_step_up_verify,
    check_login_tenant_email_not_blocked,
    record_login_tenant_email_failure,
)

router = APIRouter(prefix="/api/v1/platform/auth", tags=["platform-admin-auth"])

_GENERIC_ERROR = "Invalid email or password"
_DUMMY_HASH = hash_password("platform-admin-dummy-password")
# Platform admins have no tenant; the shared tenant+email limiter buckets use this id.
_NO_TENANT = 0


class PlatformAdminLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=1024)
    turnstile_token: str | None = Field(default=None, max_length=4096)


class PlatformAdminCodeIn(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=16)


class PlatformAdminResendIn(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)


class PlatformAdminCodeRequiredOut(BaseModel):
    step: str = "code_required"
    challenge_id: str
    expires_in_seconds: int = CODE_TTL_MINUTES * 60


class PlatformAdminMeOut(BaseModel):
    id: int
    email: str
    is_super_admin: bool
    must_change_password: bool = False


class PlatformAdminChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


def _me(admin: PlatformAdmin) -> PlatformAdminMeOut:
    return PlatformAdminMeOut(id=admin.id, email=admin.email, is_super_admin=bool(admin.is_super_admin),
                              must_change_password=bool(admin.must_change_password))


def _code_required(ch: PlatformAdminLoginChallenge) -> PlatformAdminCodeRequiredOut:
    return PlatformAdminCodeRequiredOut(challenge_id=ch.id)


@router.post("/login", response_model=PlatformAdminCodeRequiredOut)
async def platform_admin_login(body: PlatformAdminLoginIn, request: Request, db: AsyncSession = Depends(get_db)):
    """Step 1. A correct password only sends a code; no cookie is set here."""
    email_norm = body.email.strip().lower()
    await rate_limit_login_ip(request)
    await check_login_tenant_email_not_blocked(request, _NO_TENANT, email_norm)   # only FAILED sign-ins count (owner 2026-12-15)
    await assert_turnstile_if_armed(request, email_norm, body.turnstile_token)

    admin = await db.scalar(select(PlatformAdmin).where(func.lower(PlatformAdmin.email) == email_norm))
    password_ok = verify_password(body.password, admin.password_hash if admin else _DUMMY_HASH)
    if admin is None or not password_ok or not admin.is_active:
        count = await record_password_failure(email_norm)
        record_login_tenant_email_failure(_NO_TENANT, email_norm)
        await record_auth_event(request, "login_password_failed", email_norm, admin.id if admin else None)
        if count == LOGIN_PASSWORD_TURNSTILE_THRESHOLD:
            await record_auth_event(request, "locked", email_norm, admin.id if admin else None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_GENERIC_ERROR)

    await rate_limit_login_step_up_issue(request, _NO_TENANT, email_norm)
    ch = await issue_code(db, admin)
    await record_auth_event(request, "code_sent", email_norm, admin.id)
    return _code_required(ch)


@router.post("/resend-code", response_model=PlatformAdminCodeRequiredOut)
async def platform_admin_resend_code(body: PlatformAdminResendIn, request: Request, db: AsyncSession = Depends(get_db)):
    """New code for the same sign-in. Wrong-attempt count carries over, so one password check never buys more than 5 guesses."""
    ch = await load_open_challenge(db, body.challenge_id, allow_expired_within=RESEND_MAX_AGE_AFTER_EXPIRY)
    admin = await db.get(PlatformAdmin, ch.admin_id) if ch else None
    email_norm = admin.email.strip().lower() if admin else ""
    await rate_limit_login_ip(request)
    await rate_limit_login_step_up_issue(request, _NO_TENANT, email_norm)
    if ch is None or admin is None or not admin.is_active or ch.attempts >= MAX_CODE_ATTEMPTS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Sign in again.")
    new_ch = await issue_code(db, admin, carry_attempts=ch.attempts)
    await record_auth_event(request, "code_sent", email_norm, admin.id)
    return _code_required(new_ch)


@router.post("/verify-code", response_model=PlatformAdminMeOut)
async def platform_admin_verify_code(
    body: PlatformAdminCodeIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)
):
    """Step 2. Only a valid, unexpired, unused code sets the session cookie."""
    row = await db.scalar(
        select(PlatformAdminLoginChallenge).where(PlatformAdminLoginChallenge.id == body.challenge_id.strip())
    )
    admin = await db.get(PlatformAdmin, row.admin_id) if row else None
    email_norm = admin.email.strip().lower() if admin else ""
    await rate_limit_login_ip(request)
    await rate_limit_login_step_up_verify(request, _NO_TENANT, email_norm)

    ok, reason = await check_code(db, body.challenge_id, body.code)
    if not ok or admin is None or not admin.is_active:
        await record_auth_event(request, "code_failed", email_norm, admin.id if admin else None)
        if reason == "too_many_attempts":
            await record_auth_event(request, "locked", email_norm, admin.id if admin else None)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"detail": "Too many incorrect codes. Sign in again.", "reason": "too_many_attempts"},
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"detail": "Invalid or expired code.", "reason": reason},
        )

    await clear_streak(email_norm)
    admin.last_login_at = datetime.now(timezone.utc)
    await db.commit()
    await record_auth_event(request, "login_ok", email_norm, admin.id)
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
async def platform_admin_logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Ends the session on the SERVER (owner 2026-12-15): a copied cookie stops working at once, not after 8 hours."""
    admin = await admin_from_session_token(db, request.cookies.get(COOKIE_NAME))
    if admin is not None:
        await end_all_sessions(db, admin.id)
        await db.commit()
        await record_auth_event(request, "logout", admin.email.strip().lower(), admin.id)
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict")
    return {"ok": True}


@router.post("/change-password", response_model=PlatformAdminMeOut)
async def platform_admin_change_password(body: PlatformAdminChangePasswordIn, request: Request, response: Response,
                                          db: AsyncSession = Depends(get_db)):
    """Change the signed-in admin's password. Clears must_change_password, ends every other session, keeps this one signed in.
    Does not refresh the 'fresh sign-in' time: only a password + emailed code does that."""
    got = await admin_session_from_token(db, request.cookies.get(COOKIE_NAME))
    if got is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    admin, claims = got
    email_norm = admin.email.strip().lower()
    await check_login_tenant_email_not_blocked(request, _NO_TENANT, email_norm)   # same 5-wrong-per-hour guard as sign-in
    if not verify_password(body.current_password, admin.password_hash):
        record_login_tenant_email_failure(_NO_TENANT, email_norm)
        await record_auth_event(request, "password_change_failed", email_norm, admin.id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is wrong.")
    if verify_password(body.new_password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a password you have not used before.")
    admin.password_hash = hash_password(body.new_password)
    admin.must_change_password = False
    admin.updated_at = datetime.now(timezone.utc)
    admin.session_version = int(admin.session_version or 0) + 1
    await db.commit()
    await db.refresh(admin)
    await record_auth_event(request, "password_changed", email_norm, admin.id)
    response.set_cookie(COOKIE_NAME, issue_session_token(admin, auth_at=int(claims.get("auth_at", claims.get("iat", 0)))),
                        max_age=SESSION_HOURS * 3600, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict")
    return _me(admin)


@router.get("/me", response_model=PlatformAdminMeOut)
async def platform_admin_me(request: Request, db: AsyncSession = Depends(get_db)):
    admin = await admin_from_session_token(db, request.cookies.get(COOKIE_NAME))
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return _me(admin)
