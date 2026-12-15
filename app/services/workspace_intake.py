"""Platform-only workspace intake helpers (owner gate, owner profile). Intake itself is stateless: see app/utils/signup_tokens.py."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.platform import (
    PlatformOwnerProfile,
    PlatformSubscription,
    PlatformTenant,
    SubscriptionStatus,
    TenantDBStatus,
    TenantStatus,
)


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
    """One company per signup email (owner 2026-12-15): EVERY company the email owns blocks a new signup, finished or not.
    A company whose setup never finished is resumed or repaired, never duplicated."""
    if not buckets:
        return "none"
    if any(b == "active" for b in buckets):
        return "active"
    if any(b == "suspended" for b in buckets):
        return "suspended"
    if any(b == "closed" for b in buckets):
        return "closed"
    return "incomplete"


async def lookup_owned_workspaces_by_email(db: AsyncSession, email_norm: str) -> list[tuple[PlatformTenant, str | None]]:
    """
    Workspaces owned by this email on the platform: the owner profile is the only source (company people have no
    platform_users row; employees are not owners).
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
    address: dict | None = None,
) -> PlatformOwnerProfile:
    """Upsert platform owner identity (no password). Unique on email_normalized. ``address`` (street, city, region,
    postal_code, country) is the owner's own address."""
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
        _apply_owner_address(row, address)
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
    _apply_owner_address(row, address)
    db.add(row)
    await db.flush()
    return row


def _apply_owner_address(row: PlatformOwnerProfile, address: dict | None) -> None:
    if not address:
        return
    row.address_street = address.get("street")
    row.address_city = address.get("city")
    row.address_region = address.get("region")
    row.address_postal_code = address.get("postal_code")
    row.address_country = address.get("country")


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


_ACCOUNT_LABEL = {"active": "Active", "incomplete": "Setup incomplete", "suspended": "Suspended", "closed": "Closed"}
_SUBSCRIPTION_LABEL = {SubscriptionStatus.TRIAL_ACTIVE.value: "Free trial", SubscriptionStatus.ACTIVE.value: "Active", SubscriptionStatus.CANCELLED.value: "Cancelled"}


def public_intake_outcome(outcome: str) -> str:
    """What an anonymous visitor may learn: only whether the email is linked to a company. Never status, name or billing."""
    return "none" if outcome == "none" else "returning"


def company_next_step(bucket: str, slug: str) -> tuple[str, str, str, str | None]:
    """(action, button label, message, login url) for one VERIFIED owner's company. Uses only data that exists today:
    no balances, invoices, trial dates or suspension reasons (Subscription & Billing / Platform Admin are future work),
    so nothing here promises payment or automatic reactivation."""
    if bucket == "active":
        return "sign_in", "Sign in", "Your company is active. Sign in on your company web address.", tenant_login_url_for_slug(slug)
    if bucket == "incomplete":
        return "resume_setup", "Resume setup", "Setup for this company was not finished. Sign in on your company web address to continue it, or contact TruckERP support if you cannot sign in. A new signup with this email is not possible.", None
    if bucket == "suspended":
        return "contact_support", "Contact support", "This company is suspended. Contact TruckERP support to restore access; paying alone does not lift a hold.", None
    return "request_reactivation", "Request reactivation", "This company account is closed. Your records are kept under the retention policy. Ask TruckERP to review reactivation.", None


async def owner_companies_for_verified_email(db: AsyncSession, email_norm: str) -> dict | None:
    """Every company this VERIFIED email owns, each handled independently. Call only after the emailed link was verified."""
    owned = await lookup_owned_workspaces_by_email(db, email_norm)
    if not owned:
        return None
    profile = await db.scalar(select(PlatformOwnerProfile).where(PlatformOwnerProfile.email_normalized == email_norm))
    companies = []
    for tenant, sub_status in owned:
        bucket = workspace_access_bucket(tenant_status=tenant.status, subscription_status=sub_status, db_status=tenant.db_status)
        action, label, message, login_url = company_next_step(bucket, (tenant.slug or "").strip().lower())
        companies.append({
            "tenant_id": int(tenant.id), "company": tenant.name, "workspace": f"{(tenant.slug or '').lower()}.{(settings.base_domain or 'truckerp.me').lower()}",
            "plan": tenant.plan, "account_status": _ACCOUNT_LABEL[bucket], "subscription_status": _SUBSCRIPTION_LABEL.get(sub_status or "", "None"),
            "action": action, "action_label": label, "message": message, "login_url": login_url,
        })
    return {"first_name": profile.first_name if profile else "", "email": email_norm, "companies": companies,
            "support_email": (settings.platform_support_email or "support@truckerp.me").strip(), "support_phone": (settings.platform_support_phone or "").strip() or None}


async def workspace_intake_email_check(db: AsyncSession, email_norm: str) -> str:
    """Outcome string only (none | active | suspended | closed)."""
    detail = await workspace_intake_owner_check(db, email_norm)
    return str(detail["outcome"])


async def returning_owner_company_hints(db: AsyncSession, email_norm: str) -> list[dict]:
    """Company name + general status + sign-in link for each company this email owns (owner decision 2026-12-14: shown on the first page,
    before any email verification; this knowingly supersedes MASTER principle 4 for these two facts only). The status word comes from the
    same classifier the backend gate uses, so the page and the enforcement cannot disagree."""
    from app.services.workspace_access import classify

    hints = []
    for tenant, sub_status in await lookup_owned_workspaces_by_email(db, email_norm):
        access = classify(tenant, sub_status)
        slug = (tenant.slug or "").strip().lower()
        hints.append({
            "company": tenant.name,
            "general_status": access.general_status,
            "sign_in_url": tenant_login_url_for_slug(slug) if access.authenticates else None,
            "note": None if access.authenticates else access.message,
        })
    return hints
