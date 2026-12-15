"""Signed, short-lived platform admin session cookie (control plane only; separate from tenant JWTs)."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.platform_admin import PlatformAdmin

COOKIE_NAME = "platform_admin_session"
COOKIE_PATH = "/api/v1/platform"
SESSION_HOURS = 8
FRESH_SIGNIN_MINUTES = 15   # money changes (prices, grants) need a sign-in (password + emailed code) at most this old
_TYP = "platform_admin"


def _signing_key() -> str:
    secret = (settings.jwt_secret or "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET is not configured")
    return hmac.new(secret.encode("utf-8"), b"platform-admin-session-v1", hashlib.sha256).hexdigest()


def _pw_fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:16]


def issue_session_token(admin: PlatformAdmin, *, auth_at: int | None = None) -> str:
    """auth_at = when the password + emailed code were last proven; kept across a password change, never refreshed by it."""
    now = datetime.now(timezone.utc)
    payload = {
        "typ": _TYP,
        "sub": str(admin.id),
        "pw": _pw_fingerprint(admin.password_hash),
        "sv": int(admin.session_version or 0),
        "iat": int(now.timestamp()),
        "auth_at": int(auth_at if auth_at is not None else now.timestamp()),
        "exp": int((now + timedelta(hours=SESSION_HOURS)).timestamp()),
    }
    return jwt.encode(payload, _signing_key(), algorithm="HS256")


async def admin_session_from_token(db: AsyncSession, token: str | None) -> tuple[PlatformAdmin, dict] | None:
    """(active admin, token claims) for a valid token, else None. Invalid when the password changed or the session was ended."""
    if not token:
        return None
    try:
        data = jwt.decode(token, _signing_key(), algorithms=["HS256"], options={"require": ["exp", "sub"]})
        if data.get("typ") != _TYP:
            return None
        admin_id = int(data["sub"])
    except (jwt.PyJWTError, ValueError, TypeError, RuntimeError):
        return None
    admin = await db.scalar(select(PlatformAdmin).where(PlatformAdmin.id == admin_id))
    if admin is None or not admin.is_active:
        return None
    if not hmac.compare_digest(str(data.get("pw", "")), _pw_fingerprint(admin.password_hash)):
        return None
    if int(data.get("sv", 0)) != int(admin.session_version or 0):   # ended by logout / password change (cookies without "sv" = 0)
        return None
    return admin, data


async def admin_from_session_token(db: AsyncSession, token: str | None) -> PlatformAdmin | None:
    """Return the active admin for a valid token, else None."""
    got = await admin_session_from_token(db, token)
    return got[0] if got else None


async def end_all_sessions(db: AsyncSession, admin_id: int) -> None:
    """Server-side sign-out: every cookie issued so far for this admin stops working (the caller commits)."""
    await db.execute(update(PlatformAdmin).where(PlatformAdmin.id == int(admin_id))
                     .values(session_version=PlatformAdmin.session_version + 1))


def require_password_changed(admin: PlatformAdmin) -> None:
    """A temporary password may be used only to set a new one (owner 2026-12-15)."""
    if admin.must_change_password:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="PASSWORD_CHANGE_REQUIRED")


def require_fresh_signin(claims: dict) -> None:
    """Money changes need a recent full sign-in (password + emailed code), not just a live session."""
    at = int(claims.get("auth_at", claims.get("iat", 0)))
    if datetime.now(timezone.utc).timestamp() - at > FRESH_SIGNIN_MINUTES * 60:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"For safety, sign out and sign in again (with the emailed code) before this change: your last sign-in was more than {FRESH_SIGNIN_MINUTES} minutes ago.",
        )
