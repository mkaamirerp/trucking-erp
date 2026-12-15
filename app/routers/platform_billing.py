"""Platform billing catalogue and grants (owner 2026-12-15). Console routes need the Platform admin session; publishing prices and
changing grants need a super admin (MASTER C3: price publication and grants are restricted to the owner). Nothing here charges,
invoices or restricts a company. The public route returns only the published price list, never company data."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform import BillingAuditEvent, CatalogueVersion, PlatformTenant, SubscriptionGrant
from app.models.platform_admin import PlatformAdmin
from app.services import billing_catalogue as bc
from app.services.account_number import account_number
from app.services.platform_admin_session import COOKIE_NAME, admin_session_from_token, require_fresh_signin, require_password_changed
from app.services.subscription_state import TRIAL_DAYS, view_for_tenant, views_for_tenants

router = APIRouter(prefix="/api/v1/platform/billing", tags=["platform-billing"])
public_router = APIRouter(prefix="/api/v1/public", tags=["public-catalogue"])


async def platform_admin(request: Request, db: AsyncSession = Depends(get_db)) -> PlatformAdmin:
    got = await admin_session_from_token(db, request.cookies.get(COOKIE_NAME))
    if got is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    require_password_changed(got[0])
    request.state.platform_claims = got[1]
    return got[0]


async def platform_owner(request: Request, admin: PlatformAdmin = Depends(platform_admin)) -> PlatformAdmin:
    """Owner-only AND a fresh full sign-in: publishing prices and changing grants are money decisions (MASTER C3)."""
    if not admin.is_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the Platform owner can change prices or grants")
    require_fresh_signin(request.state.platform_claims)
    return admin


class PriceLine(BaseModel):
    package_code: str
    offered: bool
    monthly_cents: int | None = Field(default=None, ge=0)
    annual_cents: int | None = Field(default=None, ge=0)
    included_units: int = Field(default=0, ge=0)
    included_seats: int = Field(default=0, ge=0)
    extra_unit_cents: int | None = Field(default=None, ge=0)
    extra_seat_cents: int | None = Field(default=None, ge=0)


class DraftIn(BaseModel):
    trial_days: int = Field(ge=1, le=90)
    note: str | None = Field(default=None, max_length=2000)
    lines: list[PriceLine]


class ReasonIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class GrantIn(BaseModel):
    kind: str = "INTERNAL_NON_BILLABLE"
    reason: str = Field(min_length=1, max_length=2000)
    review_by: date


def _line_out(r) -> dict:
    return {k: getattr(r, k) for k in PriceLine.model_fields}


async def _version_out(db: AsyncSession, v: CatalogueVersion) -> dict:
    return {
        "id": v.id, "version_no": v.version_no, "status": v.status, "currency": v.currency, "trial_days": v.trial_days, "note": v.note,
        "created_by": v.created_by, "created_at": v.created_at, "published_by": v.published_by, "published_at": v.published_at,
        "publish_reason": v.publish_reason, "retired_at": v.retired_at,
        "lines": [_line_out(r) for r in await bc.version_lines(db, v.id)],
    }


@router.get("/catalogue")
async def list_catalogue(db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    versions = (await db.execute(select(CatalogueVersion).order_by(CatalogueVersion.version_no.desc()))).scalars().all()
    cur = next((v for v in versions if v.status == "PUBLISHED"), None)
    return {"default_trial_days": TRIAL_DAYS, "current_version_id": cur.id if cur else None,
            "packages": list(bc.PAID_PACKAGES), "versions": [await _version_out(db, v) for v in versions]}


@router.post("/catalogue/versions", status_code=201)
async def create_version(body: DraftIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    v = await bc.create_draft(db, trial_days=body.trial_days, note=body.note,
                              lines=[bc.PriceLineIn(**ln.model_dump()) for ln in body.lines], actor=admin.email)
    out = await _version_out(db, v)
    await db.commit()
    return out


@router.delete("/catalogue/versions/{version_id}", status_code=204)
async def delete_version(version_id: int, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    await bc.delete_draft(db, version_id, actor=admin.email)
    await db.commit()


@router.post("/catalogue/versions/{version_id}/publish")
async def publish_version(version_id: int, body: ReasonIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    v = await bc.publish(db, version_id, reason=body.reason, actor=admin.email)
    out = await _version_out(db, v)
    await db.commit()
    return out


def _grant_out(g: SubscriptionGrant) -> dict:
    return {"id": g.id, "kind": g.kind, "reason": g.reason, "starts_at": g.starts_at, "review_by": g.review_by, "granted_by": g.granted_by,
            "revoked_at": g.revoked_at, "revoked_by": g.revoked_by, "revoke_reason": g.revoke_reason}


@router.get("/tenants/{tenant_id}")
async def tenant_billing(tenant_id: int, db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    if await db.get(PlatformTenant, tenant_id) is None:
        raise HTTPException(status_code=404, detail="Company not found")
    grants = (await db.execute(select(SubscriptionGrant).where(SubscriptionGrant.tenant_id == tenant_id)
                               .order_by(SubscriptionGrant.created_at.desc()))).scalars().all()
    events = (await db.execute(select(BillingAuditEvent).where(BillingAuditEvent.tenant_id == tenant_id)
                               .order_by(BillingAuditEvent.created_at.desc()).limit(50))).scalars().all()
    tenant = await db.get(PlatformTenant, tenant_id)
    return {"tenant_id": tenant_id, "account_no": account_number(tenant_id), "name": tenant.name, "slug": tenant.slug,
            "subscription": await view_for_tenant(db, tenant_id), "grants": [_grant_out(g) for g in grants],
            "audit": [{"action": e.action, "actor": e.actor, "detail": e.detail, "created_at": e.created_at} for e in events]}


@router.get("/accounts")
async def list_accounts(db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    """Billing → Overview: every company with its account number and current subscription view. Read-only."""
    tenants = (await db.execute(select(PlatformTenant).order_by(PlatformTenant.id))).scalars().all()
    views = await views_for_tenants(db, [t.id for t in tenants])
    return [{"tenant_id": t.id, "account_no": account_number(t.id), "name": t.name, "slug": t.slug,
             "subscription": views[t.id]} for t in tenants]


@router.post("/tenants/{tenant_id}/grants", status_code=201)
async def add_grant(tenant_id: int, body: GrantIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    g = await bc.create_grant(db, tenant_id, kind=body.kind, reason=body.reason, review_by=body.review_by, actor=admin.email)
    out = _grant_out(g)
    await db.commit()
    return out


@router.post("/tenants/{tenant_id}/grants/{grant_id}/revoke")
async def revoke(tenant_id: int, grant_id: int, body: ReasonIn, db: AsyncSession = Depends(get_db),
                 admin: PlatformAdmin = Depends(platform_owner)):
    g = await bc.revoke_grant(db, tenant_id, grant_id, reason=body.reason, actor=admin.email)
    out = _grant_out(g)
    await db.commit()
    return out


@public_router.get("/catalogue")
async def public_catalogue(db: AsyncSession = Depends(get_db)):
    """The published price list for the landing and signup pages. No company data. Empty until the owner publishes a version."""
    v = await bc.current_version(db)
    if v is None:
        return {"published": False, "trial_days": TRIAL_DAYS, "currency": "CAD", "packages": []}
    return {"published": True, "version_no": v.version_no, "trial_days": v.trial_days, "currency": v.currency,
            "packages": [_line_out(r) for r in await bc.version_lines(db, v.id) if r.offered]}
