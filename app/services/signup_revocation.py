"""Cancelled signup attempts (owner approval 2026-12-14). Keeps the stateless pre-OTP design: nothing about a signup is stored until the
owner cancels; then only a hash of the attempt id is recorded until the attempt's longest link would have expired anyway."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import SignupAttemptRevocation
from app.utils.signup_tokens import TTL_INTAKE, attempt_id_from_claims


def hash_attempt_id(aid: str) -> str:
    return hashlib.sha256(("signup-attempt:" + aid).encode("utf-8")).hexdigest()


async def is_revoked(db: AsyncSession, claims: dict | None) -> bool:
    aid = attempt_id_from_claims(claims)
    if not aid:
        return False
    row = await db.scalar(select(SignupAttemptRevocation.attempt_hash).where(
        SignupAttemptRevocation.attempt_hash == hash_attempt_id(aid), SignupAttemptRevocation.expires_at > datetime.now(timezone.utc)))
    return row is not None


async def live_or_none(db: AsyncSession, claims: dict | None) -> dict | None:
    """The claims when their attempt was not cancelled, else None (callers treat it exactly like a missing/expired cookie)."""
    if claims is None or await is_revoked(db, claims):
        return None
    return claims


async def revoke_attempt(db: AsyncSession, claims: dict | None, *, sweep: bool = True) -> bool:
    """Record the attempt as cancelled and sweep expired records. Does not commit. Only this attempt is affected."""
    now = datetime.now(timezone.utc)
    if sweep:
        await db.execute(delete(SignupAttemptRevocation).where(SignupAttemptRevocation.expires_at < now))
    aid = attempt_id_from_claims(claims)
    if not aid:
        return False
    h = hash_attempt_id(aid)
    if await db.scalar(select(SignupAttemptRevocation.attempt_hash).where(SignupAttemptRevocation.attempt_hash == h)) is None:
        db.add(SignupAttemptRevocation(attempt_hash=h, revoked_at=now, expires_at=now + TTL_INTAKE + timedelta(hours=1)))
    return True
