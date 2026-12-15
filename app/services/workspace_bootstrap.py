"""Create a new company: platform tenant + owner profile + subscription, then provision its own database.

Company people have no platform_users / user-map / membership rows. The platform keeps only the owner profile and the
tenant; the owner's login (tenant_users) and person (people) are created in the company database.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import (
    PlatformSubscription,
    PlatformTenant,
    SubscriptionPlan,
    SubscriptionStatus,
    TenantDBStatus,
    TenantStatus,
)
from app.services.tenant_auth_constants import TENANT_AUTH_TENANT
from app.services.billing_catalogue import current_trial_days
from app.services.subscription_state import TRIAL_DAYS, trial_window, valid_package_code
from app.services.tenant_provisioning import provision_tenant_db
from app.services.workspace_intake import ensure_platform_owner_profile


async def provision_new_company(
    db: AsyncSession,
    *,
    owner_email: str,
    owner_first_name: str,
    owner_last_name: str,
    owner_phone: str,
    owner_password_hash: str | None,
    normalized_slug: str,
    company_name: str,
    country_code: str | None = None,
    email_verified: bool = True,
    now: datetime | None = None,
    owner_address: dict | None = None,
    owner_mobile_phone: str | None = None,
    owner_work_phone: str | None = None,
    package_code: str | None = None,
) -> PlatformTenant:
    """Platform DB rows + company database (same transaction as the caller)."""
    if now is None:
        now = datetime.now(timezone.utc)

    owner_profile = await ensure_platform_owner_profile(
        db,
        email=owner_email,
        first_name=owner_first_name,
        last_name=owner_last_name,
        phone=owner_phone,
        email_verified=email_verified,
        now=now,
        address=owner_address,
    )

    tenant = PlatformTenant(
        name=company_name,
        slug=normalized_slug,
        status=TenantStatus.PENDING_SETUP.value,
        db_status=TenantDBStatus.NOT_CREATED.value,
        country_code=country_code,
        owner_profile_id=owner_profile.id,
        tenant_auth_mode=TENANT_AUTH_TENANT,
    )
    db.add(tenant)
    await db.flush()

    # The trial clock starts only once the company database exists (below); a failed creation consumes no trial time.
    subscription = PlatformSubscription(
        tenant_id=tenant.id,
        plan=SubscriptionPlan.TRIAL.value,
        status=SubscriptionStatus.TRIAL_ACTIVE.value,
        package_code=valid_package_code(package_code),
        trial_started_at=None,
        trial_ends_at=None,
    )
    db.add(subscription)
    await db.flush()

    tenant = await provision_tenant_db(
        int(tenant.id),
        db,
        activate=True,
        creator_first_name=owner_first_name,
        creator_last_name=owner_last_name,
        creator_email=owner_email,
        creator_password_hash=owner_password_hash,
        creator_address=owner_address,
        creator_mobile_phone=owner_mobile_phone,
        creator_work_phone=owner_work_phone,
    )
    days, version_id = await current_trial_days(db, TRIAL_DAYS)   # trial length from the published Platform catalogue
    subscription.trial_started_at, subscription.trial_ends_at = trial_window(datetime.now(timezone.utc), days)
    subscription.catalogue_version_id = version_id
    await db.flush()  # persist READY/ACTIVE and the trial window before callers refresh the row
    return tenant
