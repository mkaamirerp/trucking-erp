"""Platform-only workspace intake helpers (tokens, expiry, continuation cookie)."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.workspace_intake import (
    WORKSPACE_INTAKE_COOKIE_NAME,
    WORKSPACE_INTAKE_STATUS_CONSUMED,
    WORKSPACE_INTAKE_STATUS_EMAILED,
    WORKSPACE_INTAKE_STATUS_EXPIRED,
    WORKSPACE_INTAKE_STATUS_PENDING,
)
from app.core.config import settings
from app.models.platform import (
    PlatformOwnerProfile,
    PlatformSubscription,
    PlatformTenant,
    PlatformUser,
    PlatformWorkspaceIntakeRequest,
    SubscriptionStatus,
    TenantDBStatus,
    TenantMembership,
    TenantStatus,
)


def hash_intake_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def hash_ip_for_abuse(ip: str | None) -> str | None:
    if not ip:
        return None
    return hashlib.sha256(f"ip:{ip}".encode("utf-8")).hexdigest()[:32]


def hash_user_agent(ua: str | None) -> str | None:
    if not ua:
        return None
    return hashlib.sha256(ua.encode("utf-8")).hexdigest()[:32]


def normalize_phone_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def parse_continuation_cookie(raw: str | None) -> tuple[str, str] | None:
    if not raw or "." not in raw:
        return None
    left, _, right = raw.partition(".")
    if not left or not right:
        return None
    return left, right


async def maybe_expire_row(db: AsyncSession, row: PlatformWorkspaceIntakeRequest, now: datetime) -> None:
    if row.status == WORKSPACE_INTAKE_STATUS_CONSUMED:
        return
    if row.status == WORKSPACE_INTAKE_STATUS_EXPIRED:
        return
    if now <= row.expires_at:
        return
    if row.status in (WORKSPACE_INTAKE_STATUS_PENDING, WORKSPACE_INTAKE_STATUS_EMAILED):
        row.status = WORKSPACE_INTAKE_STATUS_EXPIRED
        row.updated_at = now
        await db.flush()


async def load_emailed_row_by_intake_token(
    db: AsyncSession, token_raw: str, now: datetime
) -> PlatformWorkspaceIntakeRequest | None:
    th = hash_intake_secret(token_raw)
    row = await db.scalar(select(PlatformWorkspaceIntakeRequest).where(PlatformWorkspaceIntakeRequest.intake_token_hash == th))
    if not row:
        return None
    await maybe_expire_row(db, row, now)
    return row


async def load_consumed_row_by_continuation(
    db: AsyncSession, request: Request, now: datetime
) -> PlatformWorkspaceIntakeRequest | None:
    raw_cookie = request.cookies.get(WORKSPACE_INTAKE_COOKIE_NAME)
    parsed = parse_continuation_cookie(raw_cookie)
    if not parsed:
        return None
    row_id, secret = parsed
    row = await db.scalar(select(PlatformWorkspaceIntakeRequest).where(PlatformWorkspaceIntakeRequest.id == row_id))
    if not row:
        return None
    await maybe_expire_row(db, row, now)
    if row.status != WORKSPACE_INTAKE_STATUS_CONSUMED:
        return None
    if not row.continuation_token_hash or not row.continuation_expires_at:
        return None
    if now > row.continuation_expires_at:
        return None
    if hash_intake_secret(secret) != row.continuation_token_hash:
        return None
    return row


def tenant_login_url_for_slug(slug: str) -> str:
    base = (settings.base_domain or "truckerp.me").strip().lower()
    slug_clean = (slug or "").strip().lower()
    return f"https://{slug_clean}.{base}/login"


def workspace_access_bucket(
    *,
    tenant_status: str,
    subscription_status: str | None,
    db_status: str | None,
) -> str:
    """
    Per owned workspace: active | suspended | closed | incomplete (incomplete does not block intake).
    Platform DB only; does not inspect tenant databases.
    """
    if tenant_status in (
        TenantStatus.PENDING.value,
        TenantStatus.PROVISIONING.value,
        TenantStatus.PENDING_SETUP.value,
    ):
        return "incomplete"
    if (db_status or "") != TenantDBStatus.READY.value:
        return "incomplete"
    if tenant_status == TenantStatus.SUSPENDED.value:
        return "suspended"
    if subscription_status == SubscriptionStatus.CANCELLED.value:
        return "closed"
    if tenant_status == TenantStatus.ACTIVE.value and subscription_status in (
        SubscriptionStatus.TRIAL_ACTIVE.value,
        SubscriptionStatus.ACTIVE.value,
        None,
    ):
        return "active"
    return "closed"


def aggregate_intake_owner_outcome(buckets: list[str]) -> str:
    if not buckets:
        return "none"
    blocking = [b for b in buckets if b != "incomplete"]
    if not blocking:
        return "none"
    if any(b == "active" for b in blocking):
        return "active"
    if any(b == "suspended" for b in blocking):
        return "suspended"
    return "closed"


async def lookup_owned_workspaces_by_email(db: AsyncSession, email_norm: str) -> list[tuple[PlatformTenant, str | None]]:
    """
    Workspaces owned by this email on the platform (owner_profile_id or legacy break-glass).
    Employees with platform_users but is_break_glass_owner=false return [] unless linked via owner profile.
    """
    email_norm = (email_norm or "").lower().strip()
    if not email_norm or "@" not in email_norm:
        return []

    tenant_ids: set[int] = set()

    owner_profile_id = await db.scalar(
        select(PlatformOwnerProfile.id).where(PlatformOwnerProfile.email_normalized == email_norm)
    )
    if owner_profile_id:
        for tid in await db.scalars(
            select(PlatformTenant.id).where(PlatformTenant.owner_profile_id == owner_profile_id)
        ):
            tenant_ids.add(int(tid))

    user_id = await db.scalar(
        select(PlatformUser.id).where(func.lower(PlatformUser.email) == email_norm)
    )
    if user_id:
        for tid in await db.scalars(
            select(TenantMembership.tenant_id).where(
                TenantMembership.user_id == user_id,
                TenantMembership.is_break_glass_owner.is_(True),
            )
        ):
            tenant_ids.add(int(tid))

    if not tenant_ids:
        return []

    tenants = (
        await db.scalars(select(PlatformTenant).where(PlatformTenant.id.in_(tenant_ids)).order_by(PlatformTenant.id))
    ).all()

    out: list[tuple[PlatformTenant, str | None]] = []
    for tenant in tenants:
        sub_status = await db.scalar(
            select(PlatformSubscription.status)
            .where(PlatformSubscription.tenant_id == tenant.id)
            .order_by(PlatformSubscription.created_at.desc())
            .limit(1)
        )
        out.append((tenant, sub_status))
    return out


async def ensure_platform_owner_profile(
    db: AsyncSession,
    *,
    email: str,
    first_name: str,
    last_name: str,
    phone: str,
    email_verified: bool,
    now: datetime,
) -> PlatformOwnerProfile:
    """Upsert platform owner identity (no password). Unique on email_normalized."""
    email_norm = (email or "").strip().lower()
    fn = (first_name or "").strip()
    ln = (last_name or "").strip()
    phone_clean = (phone or "").strip()
    if not fn or not ln or not phone_clean:
        raise ValueError("owner_profile_missing_field")
    row = await db.scalar(select(PlatformOwnerProfile).where(PlatformOwnerProfile.email_normalized == email_norm))
    if row:
        row.first_name = fn
        row.last_name = ln
        row.email = email_norm
        row.phone = phone_clean
        if email_verified and row.email_verified_at is None:
            row.email_verified_at = now
        row.updated_at = now
        await db.flush()
        return row
    row = PlatformOwnerProfile(
        first_name=fn,
        last_name=ln,
        email=email_norm,
        email_normalized=email_norm,
        phone=phone_clean,
        email_verified_at=now if email_verified else None,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    await db.flush()
    return row


async def workspace_intake_owner_check(db: AsyncSession, email_norm: str) -> dict:
    """
    Owner email gate for public intake.
    Outcomes: none | active | suspended | closed (legacy API alias: reactivate → closed).
    Active owners receive concrete workspace sign-in URLs for their slug(s).
    """
    owned = await lookup_owned_workspaces_by_email(db, email_norm)
    buckets: list[str] = []
    login_urls: list[str] = []
    seen_slugs: set[str] = set()
    for tenant, sub_status in owned:
        bucket = workspace_access_bucket(
            tenant_status=tenant.status,
            subscription_status=sub_status,
            db_status=tenant.db_status,
        )
        buckets.append(bucket)
        if bucket == "active" and tenant.slug:
            slug = tenant.slug.strip().lower()
            if slug and slug not in seen_slugs:
                seen_slugs.add(slug)
                login_urls.append(tenant_login_url_for_slug(slug))
    outcome = aggregate_intake_owner_outcome(buckets)
    return {
        "outcome": outcome,
        "login_urls": login_urls,
        "support_email": (settings.platform_support_email or "support@truckerp.me").strip(),
        "support_phone": (settings.platform_support_phone or "").strip() or None,
    }


async def workspace_intake_email_check(db: AsyncSession, email_norm: str) -> str:
    """Outcome string only (none | active | suspended | closed)."""
    detail = await workspace_intake_owner_check(db, email_norm)
    return str(detail["outcome"])


async def intake_selected_package_for_signup(
    request: Request, db: AsyncSession, signup_email_norm: str, now: datetime
) -> str | None:
    """
    If a valid continuation cookie matches this signup email, return selected_package_code for onboarding payload.
    """
    row = await load_consumed_row_by_continuation(db, request, now)
    if not row:
        return None
    if (row.email or "").lower().strip() != signup_email_norm:
        return None
    return row.selected_package_code
