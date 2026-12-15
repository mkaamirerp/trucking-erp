"""Platform admin sign-in guards: failed-password streak, Turnstile gate, audit events, emailed code challenges.

Thresholds, window maths, Turnstile helpers, OTP generation/hash/expiry and the OTP email sender are the tenant-login
ones (login_password_abuse, app.utils.otp, app.utils.email); only storage differs (platform_admin_* tables).
"""

from __future__ import annotations

import hmac
import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.platform_admin import (
    PlatformAdmin,
    PlatformAdminAuthEvent,
    PlatformAdminLoginChallenge,
    PlatformAdminLoginFailStreak,
)
from app.services.login_failure_audit import email_fingerprint
from app.services.login_password_abuse import (
    LOGIN_PASSWORD_FAIL_WINDOW_SECONDS,
    LOGIN_PASSWORD_TURNSTILE_THRESHOLD,
    _mark_request_turnstile_verified,
    _request_already_verified_turnstile,
    _utcnow,
)
from app.services.turnstile import verify_turnstile_token, turnstile_enabled
from app.utils.email import send_otp_email_for_purpose
from app.utils.otp import generate_otp, get_otp_expiration, hash_otp

logger = logging.getLogger(__name__)

CODE_TTL_MINUTES = 10
MAX_CODE_ATTEMPTS = 5
RESEND_MAX_AGE_AFTER_EXPIRY = timedelta(minutes=20)
_OTP_PURPOSE = "login_step_up"

EVENTS = frozenset(
    {"login_password_failed", "code_sent", "code_failed", "login_ok", "logout", "locked", "unlocked",
     "password_changed", "password_change_failed"}
)


async def record_auth_event(request: Request | None, event: str, email_norm: str, admin_id: int | None = None) -> None:
    """Append one audit row (best effort: an audit failure must not break sign-in). Never pass passwords or codes."""
    assert event in EVENTS, event
    ip = (request.client.host if request is not None and request.client else None)
    ua = ((request.headers.get("user-agent") or "")[:500] or None) if request is not None else None
    logger.info("event=platform_admin_auth auth_event=%s admin_id=%s fp=%s", event, admin_id, email_fingerprint(email_norm))
    try:
        async with AsyncSessionLocal() as adb:
            adb.add(
                PlatformAdminAuthEvent(
                    event=event,
                    admin_id=admin_id,
                    email_fingerprint=email_fingerprint(email_norm),
                    ip=(ip or None) and ip[:45],
                    user_agent=ua,
                )
            )
            await adb.commit()
    except SQLAlchemyError as exc:
        logger.warning("platform_admin_auth_event_persist_failed event=%s err=%s", event, exc)


# ---- failed-password streak (same 1h window and Turnstile threshold as tenant login) ----


async def streak_count(email_norm: str) -> int:
    cutoff = _utcnow() - timedelta(seconds=float(LOGIN_PASSWORD_FAIL_WINDOW_SECONDS))
    async with AsyncSessionLocal() as adb:
        row = await adb.scalar(
            select(PlatformAdminLoginFailStreak).where(
                PlatformAdminLoginFailStreak.email_fingerprint == email_fingerprint(email_norm),
                PlatformAdminLoginFailStreak.window_started_at >= cutoff,
            )
        )
        return int(row.streak_count) if row else 0


async def record_password_failure(email_norm: str) -> int:
    """Atomic upsert; the streak restarts when the 1h window has passed. Returns the new count."""
    now = _utcnow()
    cutoff = now - timedelta(seconds=float(LOGIN_PASSWORD_FAIL_WINDOW_SECONDS))
    t = PlatformAdminLoginFailStreak.__table__
    stmt = pg_insert(t).values(
        email_fingerprint=email_fingerprint(email_norm), streak_count=1, window_started_at=now, updated_at=now
    )
    expired = t.c.window_started_at < cutoff
    stmt = stmt.on_conflict_do_update(
        index_elements=[t.c.email_fingerprint],
        set_={
            "streak_count": case((expired, 1), else_=t.c.streak_count + 1),
            "window_started_at": case((expired, now), else_=t.c.window_started_at),
            "updated_at": now,
        },
    ).returning(t.c.streak_count)
    async with AsyncSessionLocal() as adb:
        count = int((await adb.execute(stmt)).scalar_one())
        await adb.commit()
    return count


async def clear_streak(email_norm: str) -> int:
    async with AsyncSessionLocal() as adb:
        res = await adb.execute(
            delete(PlatformAdminLoginFailStreak).where(
                PlatformAdminLoginFailStreak.email_fingerprint == email_fingerprint(email_norm)
            )
        )
        await adb.commit()
        return int(res.rowcount or 0)


async def assert_turnstile_if_armed(request: Request, email_norm: str, token: str | None) -> None:
    """Before the password check: after 3 failures require a passing Turnstile (when configured). 403, nothing revealed."""
    if not (settings.turnstile_secret_key or "").strip():
        return
    if await streak_count(email_norm) < LOGIN_PASSWORD_TURNSTILE_THRESHOLD:
        return
    if not turnstile_enabled():
        # Secret without site key: the page cannot show the check (owner 2026-12-15 dead end). Do not block; log loudly.
        logger.error("event=turnstile_configuration_error scope=platform_admin CONFIGURATION: TURNSTILE_SITE_KEY is empty; "
                     "the human check is skipped because browsers cannot show it. Set TURNSTILE_SITE_KEY.")
        return
    tok = (token or "").strip()
    if tok and (_request_already_verified_turnstile(request, tok) or await verify_turnstile_token(tok)):
        _mark_request_turnstile_verified(request, tok)
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "detail": "Additional verification required.",
            "turnstile_site_key": (settings.turnstile_site_key or "").strip() or None,
        },
    )


# ---- emailed sign-in code ----


async def issue_code(db, admin: PlatformAdmin, *, carry_attempts: int = 0) -> PlatformAdminLoginChallenge:
    """Supersede open challenges, store a new code hash, email the code. No session is issued here."""
    now = datetime.now(timezone.utc)
    await db.execute(
        update(PlatformAdminLoginChallenge)
        .where(
            PlatformAdminLoginChallenge.admin_id == admin.id,
            PlatformAdminLoginChallenge.consumed_at.is_(None),
            PlatformAdminLoginChallenge.superseded_at.is_(None),
        )
        .values(superseded_at=now)
    )
    code = generate_otp()
    ch = PlatformAdminLoginChallenge(
        id=str(uuid.uuid4()),
        admin_id=admin.id,
        code_hash=hash_otp(code),
        created_at=now,
        expires_at=get_otp_expiration(CODE_TTL_MINUTES),
        attempts=carry_attempts,
    )
    db.add(ch)
    await db.commit()
    try:
        await send_otp_email_for_purpose(admin.email, code, purpose=_OTP_PURPOSE)
    except Exception as exc:  # the user can request a resend
        logger.warning("platform_admin_code_send_failed admin_id=%s err=%s", admin.id, exc)
    return ch


async def load_open_challenge(db, challenge_id: str, *, allow_expired_within: timedelta | None = None):
    """The challenge if it exists and is unconsumed and unsuperseded (and unexpired, unless a grace window is given)."""
    ch = await db.scalar(
        select(PlatformAdminLoginChallenge).where(PlatformAdminLoginChallenge.id == (challenge_id or "").strip())
    )
    if ch is None or ch.consumed_at is not None or ch.superseded_at is not None:
        return None
    exp = ch.expires_at if ch.expires_at.tzinfo else ch.expires_at.replace(tzinfo=timezone.utc)
    limit = datetime.now(timezone.utc) - (allow_expired_within or timedelta(0))
    return ch if exp > limit else None


async def check_code(db, challenge_id: str, code: str) -> tuple[bool, str]:
    """Count the attempt atomically, then compare. Returns (ok, reason). Single use; 5 wrong tries kill the challenge."""
    now = datetime.now(timezone.utc)
    C = PlatformAdminLoginChallenge
    row = (
        await db.execute(
            update(C)
            .where(
                C.id == (challenge_id or "").strip(),
                C.consumed_at.is_(None),
                C.superseded_at.is_(None),
                C.expires_at > now,
                C.attempts < MAX_CODE_ATTEMPTS,
            )
            .values(attempts=C.attempts + 1)
            .returning(C.code_hash, C.attempts)
        )
    ).first()
    await db.commit()
    if row is None:
        return False, "invalid_or_expired"
    code_hash, attempts = row
    if hmac.compare_digest(hash_otp((code or "").strip()), code_hash):
        used = (
            await db.execute(
                update(C)
                .where(C.id == challenge_id.strip(), C.consumed_at.is_(None), C.superseded_at.is_(None))
                .values(consumed_at=now)
                .returning(C.id)
            )
        ).first()
        await db.commit()
        return (True, "ok") if used else (False, "invalid_or_expired")
    if attempts >= MAX_CODE_ATTEMPTS:
        await db.execute(update(C).where(C.id == challenge_id.strip()).values(superseded_at=now))
        await db.commit()
        return False, "too_many_attempts"
    return False, "wrong_code"
