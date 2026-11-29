"""Hourly platform clean-up of expired signup/login scratch rows.

Runs as an asyncio task started on API startup. A transaction-scoped Postgres advisory lock
ensures only one worker runs a given pass. Platform tables only; nothing that belongs to a
company record (platform_onboarding_payloads with a tenant_id) is ever deleted.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import (
    PlatformLoginOtpChallenge,
    PlatformOnboardingPayload,
    PlatformOTPToken,
    PlatformWorkspaceIntakeRequest,
)

logger = logging.getLogger("trucking_erp.platform_cleanup")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(levelname)s:     %(name)s %(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
    logger.propagate = False

CLEANUP_INTERVAL_SECONDS = 3600
ADVISORY_LOCK_KEY = 7340120251
OTP_USED_RETENTION = timedelta(days=7)
LOGIN_CHALLENGE_GRACE = timedelta(days=1)


def otp_tokens_delete_stmt(now: datetime):
    cutoff = now - OTP_USED_RETENTION
    return delete(PlatformOTPToken).where(
        or_(
            PlatformOTPToken.expires_at < now,
            PlatformOTPToken.consumed_at < cutoff,
            PlatformOTPToken.superseded_at < cutoff,
        )
    )


def login_challenges_delete_stmt(now: datetime):
    return delete(PlatformLoginOtpChallenge).where(
        PlatformLoginOtpChallenge.expires_at < now - LOGIN_CHALLENGE_GRACE
    )


def intake_requests_delete_stmt():
    return delete(PlatformWorkspaceIntakeRequest)


def onboarding_payloads_delete_stmt():
    return delete(PlatformOnboardingPayload).where(PlatformOnboardingPayload.tenant_id.is_(None))


async def run_cleanup_once(session: AsyncSession, now: datetime | None = None) -> dict[str, int] | None:
    """One pass inside a single transaction. Returns counts per table, or None if another worker holds the lock."""
    now = now or datetime.now(timezone.utc)
    got = (await session.execute(select(func.pg_try_advisory_xact_lock(ADVISORY_LOCK_KEY)))).scalar()
    if not got:
        await session.rollback()
        return None
    counts = {
        "platform_otp_tokens": (await session.execute(otp_tokens_delete_stmt(now))).rowcount or 0,
        "platform_login_otp_challenges": (await session.execute(login_challenges_delete_stmt(now))).rowcount or 0,
        "platform_workspace_intake_requests": (await session.execute(intake_requests_delete_stmt())).rowcount or 0,
        "platform_onboarding_payloads": (await session.execute(onboarding_payloads_delete_stmt())).rowcount or 0,
    }
    await session.commit()
    return counts


async def platform_cleanup_loop() -> None:
    from app.core.database import AsyncSessionLocal

    while True:
        try:
            async with AsyncSessionLocal() as session:
                counts = await run_cleanup_once(session)
            if counts is None:
                logger.info("platform_cleanup skipped: another worker holds the lock")
            else:
                logger.info("platform_cleanup deleted %s", " ".join(f"{k}={v}" for k, v in counts.items()))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("platform_cleanup failed")
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
