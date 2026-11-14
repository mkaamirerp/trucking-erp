"""Signed, short-lived platform admin session cookie (control plane only; separate from tenant JWTs)."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.platform_admin import PlatformAdmin

COOKIE_NAME = "platform_admin_session"
COOKIE_PATH = "/api/v1/platform"
SESSION_HOURS = 8
_TYP = "platform_admin"


def _signing_key() -> str:
    secret = (settings.jwt_secret or "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET is not configured")
    return hmac.new(secret.encode("utf-8"), b"platform-admin-session-v1", hashlib.sha256).hexdigest()


def _pw_fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:16]


def issue_session_token(admin: PlatformAdmin) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "typ": _TYP,
        "sub": str(admin.id),
        "pw": _pw_fingerprint(admin.password_hash),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=SESSION_HOURS)).timestamp()),
    }
    return jwt.encode(payload, _signing_key(), algorithm="HS256")


async def admin_from_session_token(db: AsyncSession, token: str | None) -> PlatformAdmin | None:
    """Return the active admin for a valid token, else None. Changing the password invalidates old cookies."""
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
    return admin
