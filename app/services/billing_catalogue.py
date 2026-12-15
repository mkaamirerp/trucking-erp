"""Platform price catalogue and subscription grants (owner 2026-12-15).

No price or trial length lives in code: the Platform operator drafts a catalogue version (trial days + one price line per
package), then publishes it with a reason. Published versions never change; a change is a new version. At most one version is
PUBLISHED; publishing retires the previous one. Every action writes platform_billing_audit_events.
Grants: dated, reasoned, revocable, tied to the company id (never a slug). Observation only: nothing is charged or restricted here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.workspace_intake import WORKSPACE_INTAKE_PACKAGE_CODES
from app.models.platform import (
    BillingAuditEvent,
    CataloguePrice,
    CatalogueVersion,
    PlatformTenant,
    SubscriptionGrant,
)

PAID_PACKAGES = ("BASIC", "PRO", "ENTERPRISE")   # FREE_TRIAL has no price line: its only setting is trial_days
GRANT_KINDS = ("INTERNAL_NON_BILLABLE",)
MAX_CENTS = 100_000_000                           # $1,000,000: a typo guard, not a business rule


def _bad(msg: str) -> HTTPException:
    return HTTPException(status_code=422, detail=msg)


async def audit(db: AsyncSession, action: str, subject: str, subject_id: int | None, actor: str, *, tenant_id: int | None = None,
                detail: dict | None = None) -> None:
    db.add(BillingAuditEvent(action=action, subject=subject, subject_id=subject_id, tenant_id=tenant_id, actor=actor,
                             detail=json.dumps(detail, default=str, sort_keys=True) if detail else None,
                             created_at=datetime.now(timezone.utc)))


# ---- catalogue ---------------------------------------------------------------------------------------------------------------------
@dataclass
class PriceLineIn:
    package_code: str
    offered: bool
    monthly_cents: int | None = None
    annual_cents: int | None = None
    included_units: int = 0
    included_seats: int = 0
    extra_unit_cents: int | None = None
    extra_seat_cents: int | None = None


def validate_lines(lines: list[PriceLineIn]) -> list[PriceLineIn]:
    codes = [ln.package_code.strip().upper() for ln in lines]
    if sorted(codes) != sorted(PAID_PACKAGES):
        raise _bad(f"Give exactly one price line for each of {', '.join(PAID_PACKAGES)}")
    for ln, code in zip(lines, codes):
        ln.package_code = code
        assert code in WORKSPACE_INTAKE_PACKAGE_CODES
        for name in ("monthly_cents", "annual_cents", "extra_unit_cents", "extra_seat_cents", "included_units", "included_seats"):
            v = getattr(ln, name)
            if v is not None and (not isinstance(v, int) or v < 0 or v > MAX_CENTS):
                raise _bad(f"{code}: {name} must be a whole number from 0 to {MAX_CENTS}")
        if ln.offered and code != "ENTERPRISE" and ln.monthly_cents is None:
            raise _bad(f"{code}: an offered package needs a monthly price (Enterprise may be quote-only)")
    return lines


async def current_version(db: AsyncSession) -> CatalogueVersion | None:
    return await db.scalar(select(CatalogueVersion).where(CatalogueVersion.status == "PUBLISHED"))


async def current_trial_days(db: AsyncSession, default: int) -> tuple[int, int | None]:
    """(trial days, catalogue version id) for a trial starting now; the code default only until a catalogue is published."""
    v = await current_version(db)
    return (v.trial_days, v.id) if v is not None else (default, None)


async def version_lines(db: AsyncSession, version_id: int) -> list[CataloguePrice]:
    rows = (await db.execute(select(CataloguePrice).where(CataloguePrice.version_id == version_id))).scalars().all()
    order = {c: i for i, c in enumerate(PAID_PACKAGES)}
    return sorted(rows, key=lambda r: order.get(r.package_code, 99))


async def create_draft(db: AsyncSession, *, trial_days: int, note: str | None, lines: list[PriceLineIn], actor: str) -> CatalogueVersion:
    if not isinstance(trial_days, int) or not 1 <= trial_days <= 90:
        raise _bad("Trial length must be 1 to 90 days")
    validate_lines(lines)
    next_no = int(await db.scalar(select(func.coalesce(func.max(CatalogueVersion.version_no), 0)))) + 1
    v = CatalogueVersion(version_no=next_no, status="DRAFT", currency="CAD", trial_days=trial_days, note=(note or "").strip() or None,
                         created_by=actor, created_at=datetime.now(timezone.utc))
    db.add(v)
    await db.flush()
    for ln in lines:
        db.add(CataloguePrice(version_id=v.id, **ln.__dict__))
    await audit(db, "catalogue.draft_created", "catalogue_version", v.id, actor,
                detail={"version_no": next_no, "trial_days": trial_days, "lines": [ln.__dict__ for ln in lines]})
    await db.flush()
    return v


async def _get_version(db: AsyncSession, version_id: int, *, lock: bool = False) -> CatalogueVersion:
    q = select(CatalogueVersion).where(CatalogueVersion.id == version_id)
    v = await db.scalar(q.with_for_update() if lock else q)
    if v is None:
        raise HTTPException(status_code=404, detail="Catalogue version not found")
    return v


async def delete_draft(db: AsyncSession, version_id: int, *, actor: str) -> None:
    v = await _get_version(db, version_id, lock=True)
    if v.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft can be deleted; published versions are kept for history")
    for ln in await version_lines(db, v.id):
        await db.delete(ln)
    await db.flush()
    await db.delete(v)
    await audit(db, "catalogue.draft_deleted", "catalogue_version", version_id, actor, detail={"version_no": v.version_no})
    await db.flush()


async def publish(db: AsyncSession, version_id: int, *, reason: str, actor: str) -> CatalogueVersion:
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise _bad("Give a reason for publishing (at least 5 characters)")
    v = await _get_version(db, version_id, lock=True)
    if v.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft can be published")
    validate_lines([PriceLineIn(**{k: getattr(r, k) for k in PriceLineIn.__dataclass_fields__}) for r in await version_lines(db, v.id)])
    now = datetime.now(timezone.utc)
    prev = await db.scalar(select(CatalogueVersion).where(CatalogueVersion.status == "PUBLISHED").with_for_update())
    if prev is not None:
        prev.status, prev.retired_at = "RETIRED", now
        await db.flush()   # the partial unique index allows only one PUBLISHED row
    v.status, v.published_at, v.published_by, v.publish_reason = "PUBLISHED", now, actor, reason
    await audit(db, "catalogue.published", "catalogue_version", v.id, actor,
                detail={"version_no": v.version_no, "reason": reason, "retired_version_no": prev.version_no if prev else None})
    await db.flush()
    return v


# ---- grants ------------------------------------------------------------------------------------------------------------------------
async def active_grant(db: AsyncSession, tenant_id: int, now: datetime | None = None) -> SubscriptionGrant | None:
    now = now or datetime.now(timezone.utc)
    return await db.scalar(
        select(SubscriptionGrant)
        .where(SubscriptionGrant.tenant_id == int(tenant_id), SubscriptionGrant.revoked_at.is_(None), SubscriptionGrant.starts_at <= now)
        .order_by(SubscriptionGrant.starts_at.desc(), SubscriptionGrant.id.desc()).limit(1)
    )


async def active_grants_by_tenant(db: AsyncSession, tenant_ids, now: datetime | None = None) -> dict[int, SubscriptionGrant]:
    """One query for many companies. The pick per company is the same as active_grant() above: newest start, then highest id.
    If either ordering changes, both must change together (tests/test_subscription_groundwork.py checks they agree)."""
    now = now or datetime.now(timezone.utc)
    ids = [int(t) for t in tenant_ids]
    if not ids:
        return {}
    rows = (await db.execute(
        select(SubscriptionGrant)
        .where(SubscriptionGrant.tenant_id.in_(ids), SubscriptionGrant.revoked_at.is_(None), SubscriptionGrant.starts_at <= now)
        .order_by(SubscriptionGrant.tenant_id, SubscriptionGrant.starts_at.desc(), SubscriptionGrant.id.desc()))).scalars().all()
    out: dict[int, SubscriptionGrant] = {}
    for g in rows:
        out.setdefault(g.tenant_id, g)   # same pick as active_grant()
    return out


async def create_grant(db: AsyncSession, tenant_id: int, *, kind: str, reason: str, review_by: date, actor: str) -> SubscriptionGrant:
    if kind not in GRANT_KINDS:
        raise _bad("Unknown grant kind")
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise _bad("Give a reason for the grant (at least 5 characters)")
    today = datetime.now(timezone.utc).date()
    if review_by <= today or (review_by - today).days > 366:
        raise _bad("Review date must be in the future and within one year")
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)).with_for_update())
    if tenant is None:
        raise HTTPException(status_code=404, detail="Company not found")
    if await active_grant(db, tenant.id) is not None:
        raise HTTPException(status_code=409, detail="This company already has an active grant; revoke it first")
    now = datetime.now(timezone.utc)
    g = SubscriptionGrant(tenant_id=tenant.id, kind=kind, reason=reason, starts_at=now, review_by=review_by, granted_by=actor, created_at=now)
    db.add(g)
    await db.flush()
    await audit(db, "grant.created", "grant", g.id, actor, tenant_id=tenant.id,
                detail={"kind": kind, "reason": reason, "review_by": review_by.isoformat(), "company_slug": tenant.slug})
    await db.flush()
    return g


async def revoke_grant(db: AsyncSession, tenant_id: int, grant_id: int, *, reason: str, actor: str) -> SubscriptionGrant:
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise _bad("Give a reason for revoking (at least 5 characters)")
    g = await db.scalar(select(SubscriptionGrant).where(SubscriptionGrant.id == int(grant_id),
                                                         SubscriptionGrant.tenant_id == int(tenant_id)).with_for_update())
    if g is None:
        raise HTTPException(status_code=404, detail="Grant not found")
    if g.revoked_at is not None:
        raise HTTPException(status_code=409, detail="Grant already revoked")
    await db.execute(update(SubscriptionGrant).where(SubscriptionGrant.id == g.id)
                     .values(revoked_at=datetime.now(timezone.utc), revoked_by=actor, revoke_reason=reason))
    await audit(db, "grant.revoked", "grant", g.id, actor, tenant_id=g.tenant_id, detail={"reason": reason})
    await db.flush()
    await db.refresh(g)
    return g
