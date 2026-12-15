"""The ONE rule for a company's current subscription (owner 2026-12-15, billing groundwork).

Every reader (tenant gate, sign-in, /auth/me, feature checks, recovery, returning-owner screen) uses this, so they cannot pick
different rows: the newest by created_at, then by id. Observation only for now: trial expiry is calculated and reported but
enforces nothing; a company without any subscription keeps today's behaviour at each caller until the owner decides (review F3).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.workspace_intake import WORKSPACE_INTAKE_PACKAGE_CODES
from app.models.platform import PlatformSubscription, SubscriptionStatus

TRIAL_DAYS = 14  # used ONLY until a catalogue version is published on Platform (owner 2026-12-15: trial length is set there)


def current_subscription_query(tenant_id: int):
    return (
        select(PlatformSubscription)
        .where(PlatformSubscription.tenant_id == int(tenant_id))
        .order_by(PlatformSubscription.created_at.desc(), PlatformSubscription.id.desc())
        .limit(1)
    )


async def current_subscription(db: AsyncSession, tenant_id: int) -> PlatformSubscription | None:
    return await db.scalar(current_subscription_query(tenant_id))


TRIAL_GRACE_DAYS = 7                 # after the trial ends the company keeps full access this long (owner asked for a grace period 2026-12-15)
TRIAL_ENDED_STATUS = "TRIAL_ENDED"   # not a stored status: what the access gate sees once trial + grace are over and nothing pays or exempts


def trial_grace_ends(sub: PlatformSubscription | None) -> datetime | None:
    """When full access stops for an unpaid trial; None when this is not an unpaid trial with an end date."""
    if sub is None or sub.status != SubscriptionStatus.TRIAL_ACTIVE.value or sub.trial_ends_at is None:
        return None
    ends = sub.trial_ends_at if sub.trial_ends_at.tzinfo else sub.trial_ends_at.replace(tzinfo=timezone.utc)
    return ends + timedelta(days=TRIAL_GRACE_DAYS)


PAYMENT_OVERDUE_STATUS = "PAYMENT_OVERDUE"   # not stored: an ACTIVE company whose covered date plus grace has passed (manual billing, pf07)
PAYMENT_GRACE_DAYS = 7                        # keep equal to manual_billing.GRACE_DAYS (a test checks)


def payment_grace_ends(sub: PlatformSubscription | None) -> date | None:
    if sub is None or sub.status != SubscriptionStatus.ACTIVE.value or getattr(sub, "access_through", None) is None:
        return None
    return sub.access_through + timedelta(days=PAYMENT_GRACE_DAYS)


def payment_overdue(sub: PlatformSubscription | None, now: datetime) -> bool:
    g = payment_grace_ends(sub)
    return g is not None and now.date() > g


async def current_subscription_status(db: AsyncSession, tenant_id: int, now: datetime | None = None) -> str | None:
    """The status the access gate classifies on. Equals the stored status, except TRIAL_ENDED for an unpaid trial past its grace
    period with no internal grant. Every caller (gate, sign-in, recovery, intake) goes through here, so they cannot disagree."""
    sub = await current_subscription(db, tenant_id)
    if sub is None:
        return None
    moment = now or datetime.now(timezone.utc)
    grace_ends = trial_grace_ends(sub)
    if grace_ends is not None and moment >= grace_ends:
        from app.services.billing_catalogue import active_grant   # only looked up when the trial really is over (hot path stays one query)
        if await active_grant(db, tenant_id) is None:
            return TRIAL_ENDED_STATUS
    if payment_overdue(sub, moment):
        from app.services.billing_catalogue import active_grant
        if await active_grant(db, tenant_id) is None:
            return PAYMENT_OVERDUE_STATUS
    return sub.status


def valid_package_code(code: object) -> str | None:
    c = str(code or "").strip().upper()
    return c if c in WORKSPACE_INTAKE_PACKAGE_CODES else None


def trial_window(now: datetime, days: int = TRIAL_DAYS) -> tuple[datetime, datetime]:
    """[start, end) of a new trial that starts now (when provisioning succeeded)."""
    return now, now + timedelta(days=days)


@dataclass(frozen=True)
class SubscriptionView:
    exists: bool
    status: str | None
    package_code: str | None
    trial_started_at: str | None
    trial_ends_at: str | None
    trial_days_left: int | None
    trial_expired: bool          # the trial end date has passed (full access continues until grace_ends_at)
    catalogue_version_id: int | None = None
    internal_grant: dict | None = None    # active INTERNAL_NON_BILLABLE grant: no charges, no trial clock
    billing_state: str = "none"           # none | internal | trial | trial_expired (in grace) | trial_ended (restricted) | paid | other
    grace_ends_at: str | None = None      # end of the grace period after an unpaid trial, or after the covered date of a paid plan
    access_through: str | None = None     # paid plans: full access is guaranteed through this date


def _aware(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def view(sub: PlatformSubscription | None, now: datetime | None = None, grant=None) -> SubscriptionView:
    now = now or datetime.now(timezone.utc)
    g = None
    if grant is not None:
        g = {"id": grant.id, "kind": grant.kind, "reason": grant.reason, "review_by": grant.review_by.isoformat(),
             "review_overdue": grant.review_by < now.date()}
    if sub is None:
        return SubscriptionView(False, None, None, None, None, None, False, None, g, "internal" if g else "none")
    ends = _aware(sub.trial_ends_at)
    on_trial = sub.status == SubscriptionStatus.TRIAL_ACTIVE.value and ends is not None
    expired = bool(on_trial and now >= ends)
    days_left = max(0, (ends - now).days + (1 if (ends - now).seconds or (ends - now).microseconds else 0)) if on_trial and not expired else (0 if expired else None)
    started = _aware(getattr(sub, "trial_started_at", None))
    if g:
        state = "internal"
    elif on_trial:
        state = "trial_ended" if now >= ends + timedelta(days=TRIAL_GRACE_DAYS) else ("trial_expired" if expired else "trial")
    elif sub.status == SubscriptionStatus.ACTIVE.value:
        thr = getattr(sub, "access_through", None)
        state = "paid" if thr is None or now.date() <= thr else ("payment_overdue" if payment_overdue(sub, now) else "past_due")
    else:
        state = "other"
    return SubscriptionView(True, sub.status, getattr(sub, "package_code", None),
                            started.isoformat() if started else None, ends.isoformat() if ends else None, days_left, expired,
                            getattr(sub, "catalogue_version_id", None), g, state,
                            (ends + timedelta(days=TRIAL_GRACE_DAYS)).isoformat() if on_trial else
                            (payment_grace_ends(sub).isoformat() if payment_grace_ends(sub) else None),
                            getattr(sub, "access_through", None).isoformat() if getattr(sub, "access_through", None) else None)


def view_dict(sub: PlatformSubscription | None, now: datetime | None = None, grant=None) -> dict:
    return asdict(view(sub, now, grant))


async def view_for_tenant(db: AsyncSession, tenant_id: int) -> dict:
    from app.services.billing_catalogue import active_grant
    return view_dict(await current_subscription(db, tenant_id), grant=await active_grant(db, tenant_id))


async def views_for_tenants(db: AsyncSession, tenant_ids) -> dict[int, dict]:
    """Same result as view_for_tenant() for each company, in two queries instead of two per company (Billing → Overview).
    The ordering must stay identical to current_subscription_query(): created_at desc, then id desc. If either changes, both must."""
    from app.services.billing_catalogue import active_grants_by_tenant
    ids = [int(t) for t in tenant_ids]
    if not ids:
        return {}
    subs = (await db.execute(
        select(PlatformSubscription)
        .where(PlatformSubscription.tenant_id.in_(ids))
        .order_by(PlatformSubscription.tenant_id, PlatformSubscription.created_at.desc(), PlatformSubscription.id.desc()))).scalars().all()
    current: dict[int, PlatformSubscription] = {}
    for sub in subs:
        current.setdefault(sub.tenant_id, sub)   # same pick as current_subscription_query()
    grants = await active_grants_by_tenant(db, ids)
    return {t: view_dict(current.get(t), grant=grants.get(t)) for t in ids}
