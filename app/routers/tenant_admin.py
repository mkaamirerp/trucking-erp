"""Tenant Admin / Configuration API. Company-level setup and control.
Platform admin = SaaS control plane. Tenant admin = one company managing its own profile, settings, etc.

Business documents (invoices, pay stubs) must use canonical company profile only.
Admin UI may show fallback (owner/payload) for display safety; completeness flags
indicate when document-facing data is ready.
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant
from app.deps.tenant_db import open_tenant_session_by_id
from app.services.company_profile import ensure_company_profile, get_company_profile_row
from app.models.platform import (
    PlatformTenant,
)
from app.services.load_parser_tenant_identity_exclusion import (
    invalidate_load_parser_tenant_identity_cache,
)

from app.constants.person_onboarding import normalize_person_setup_ui_mode
from app.services.person_application_onboarding import (
    reconcile_person_application_lanes_for_tenant_ui_mode,
    set_tenant_person_setup_ui_mode,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Tenant Admin"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


class CompanyProfileOut(BaseModel):
    """Frontend-safe company profile DTO. Includes completeness and fallback signals."""

    tenant_name: str
    slug: str
    timezone: str
    base_currency: str
    country_code: str | None
    legal_name: str | None = None
    operating_name: str | None = None
    street: str | None = None
    city: str | None = None
    region: str | None = None
    postal: str | None = None
    country: str | None = None
    company_phone: str | None = None
    company_email: str | None = None
    usdot_number: str | None = None
    mc_number: str | None = None
    cvor_number: str | None = None
    operator_license: str | None = None
    hst_number: str | None = None
    has_w9_file: bool = False
    setup_completed_at: str | None = None
    # Completeness flags: true only when canonical profile has the data
    has_business_address: bool = False
    has_company_phone: bool = False
    has_company_email: bool = False
    is_document_contact_complete: bool = False
    # Fallback indicators: true when displayed value comes from owner/payload, not profile
    company_phone_is_fallback: bool = False
    company_email_is_fallback: bool = False
    address_is_fallback: bool = False
    #: People-level onboarding UI: combined vs segmented (see docs/HR_PAYROLL_ONBOARDING_LOGIC_ANCHOR.md).
    person_setup_ui_mode: str = "combined"
    #: Days a document-request applicant link stays valid (default 21, range 1–90).
    doc_request_link_expiry_days: int = 21
    #: Days a newly sent offer stays valid (default 14, range 1-90).
    offer_validity_days: int = 14


class PersonSetupUiModeOut(BaseModel):
    person_setup_ui_mode: str


class PersonSetupUiModePatch(BaseModel):
    """Admin write: only allowed enum values (422 from FastAPI if not exact)."""

    person_setup_ui_mode: Literal["combined", "segmented"]


@router.get("/company-profile", response_model=CompanyProfileOut)
async def get_company_profile(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The company's own profile, read from the company database (``company_profile``). The platform supplies only
    the company name, slug and platform settings (timezone, currency). Nothing is borrowed from the owner."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")

    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    profile = None
    async for tdb in open_tenant_session_by_id(int(tenant_id)):
        profile = await get_company_profile_row(tdb, int(tenant_id))
        break

    def _s(value: str | None) -> str | None:
        return (value or "").strip() or None

    has_addr = bool(
        profile and all(_s(getattr(profile, f"address_{k}")) for k in ("street", "city", "region", "postal", "country"))
    )
    has_phone = bool(profile and _s(profile.company_phone))
    has_email = bool(profile and _s(profile.company_email))
    doc_ready = bool(profile and _s(profile.legal_name) and has_addr and has_phone and has_email)

    return CompanyProfileOut(
        tenant_name=tenant.name,
        slug=tenant.slug,
        timezone=tenant.timezone or "America/Toronto",
        base_currency=tenant.base_currency or "USD",
        country_code=tenant.country_code,
        legal_name=_s(profile.legal_name) if profile else None,
        operating_name=_s(profile.operating_name) if profile else None,
        street=_s(profile.address_street) if profile else None,
        city=_s(profile.address_city) if profile else None,
        region=_s(profile.address_region) if profile else None,
        postal=_s(profile.address_postal) if profile else None,
        country=_s(profile.address_country) if profile else None,
        company_phone=_s(profile.company_phone) if profile else None,
        company_email=_s(profile.company_email) if profile else None,
        usdot_number=profile.usdot_number if profile else None,
        mc_number=profile.mc_number if profile else None,
        cvor_number=profile.cvor_number if profile else None,
        operator_license=profile.operator_license if profile else None,
        hst_number=profile.hst_number if profile else None,
        has_w9_file=bool(profile and profile.w9_storage_key),
        setup_completed_at=(
            profile.setup_completed_at.isoformat() if profile and profile.setup_completed_at else None
        ),
        has_business_address=has_addr,
        has_company_phone=has_phone,
        has_company_email=has_email,
        is_document_contact_complete=doc_ready,
        person_setup_ui_mode=normalize_person_setup_ui_mode(getattr(tenant, "person_setup_ui_mode", None)),
        doc_request_link_expiry_days=int(getattr(tenant, "doc_request_link_expiry_days", None) or 21),
        offer_validity_days=int(getattr(tenant, "offer_validity_days", None) or 14),
    )


@router.patch("/person-setup-ui-mode", response_model=PersonSetupUiModeOut)
async def patch_person_setup_ui_mode(
    body: PersonSetupUiModePatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update tenant person_setup_ui_mode (combined vs segmented). Tenant admin; platform DB."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    try:
        mode = await set_tenant_person_setup_ui_mode(db, tenant_id, body.person_setup_ui_mode)
    except ValueError as exc:
        if str(exc) == "tenant_not_found":
            raise HTTPException(status_code=404, detail="Tenant not found") from exc
        raise
    await db.commit()
    async for tenant_db in open_tenant_session_by_id(int(tenant_id)):
        await reconcile_person_application_lanes_for_tenant_ui_mode(tenant_db, db, int(tenant_id))
        await tenant_db.commit()
    return PersonSetupUiModeOut(person_setup_ui_mode=mode)


class DocRequestLinkExpiryOut(BaseModel):
    doc_request_link_expiry_days: int


class DocRequestLinkExpiryPatch(BaseModel):
    doc_request_link_expiry_days: int = Field(..., ge=1, le=90)


@router.patch("/doc-request-link-expiry", response_model=DocRequestLinkExpiryOut)
async def patch_doc_request_link_expiry(
    body: DocRequestLinkExpiryPatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update how many days a document-request applicant link stays valid (1–90). Tenant admin only."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.get(PlatformTenant, int(tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.doc_request_link_expiry_days = body.doc_request_link_expiry_days
    await db.commit()
    return DocRequestLinkExpiryOut(doc_request_link_expiry_days=body.doc_request_link_expiry_days)


class OfferValidityOut(BaseModel):
    offer_validity_days: int


class OfferValidityPatch(BaseModel):
    offer_validity_days: int = Field(..., ge=1, le=90)


@router.get("/offer-validity", response_model=OfferValidityOut)
async def get_offer_validity(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """How many days a newly sent offer stays valid (default 14)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.get(PlatformTenant, int(tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return OfferValidityOut(offer_validity_days=int(tenant.offer_validity_days or 14))


@router.patch("/offer-validity", response_model=OfferValidityOut)
async def patch_offer_validity(
    body: OfferValidityPatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the offer validity period (1-90 days). Applies to offers sent after the change; sent offers keep their expiry."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.get(PlatformTenant, int(tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.offer_validity_days = body.offer_validity_days
    await db.commit()
    return OfferValidityOut(offer_validity_days=body.offer_validity_days)


class OperatingNameBody(BaseModel):
    operating_name: str | None = Field(default=None, max_length=255)


@router.patch("/operating-name", response_model=OperatingNameBody)
async def patch_operating_name(
    body: OperatingNameBody,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The company's operating (DBA) name. Blank clears it. Stored in the company database."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.get(PlatformTenant, int(tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    name = (body.operating_name or "").strip() or None
    async for tdb in open_tenant_session_by_id(int(tenant_id)):
        row = await ensure_company_profile(tdb, int(tenant_id), tenant.name)
        row.operating_name = name
        await tdb.commit()
        break
    return OperatingNameBody(operating_name=name)


class BrokerIntakeSettingsOut(BaseModel):
    """Tenant policy: auto-create workspace brokers from approved global reference (header tiers A–C)."""

    broker_auto_create_from_global: bool


class BrokerIntakeSettingsPatchIn(BaseModel):
    broker_auto_create_from_global: bool


@router.get("/broker-intake-settings", response_model=BrokerIntakeSettingsOut)
async def get_broker_intake_settings(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return BrokerIntakeSettingsOut(broker_auto_create_from_global=bool(tenant.broker_auto_create_from_global))


@router.patch("/broker-intake-settings", response_model=BrokerIntakeSettingsOut)
async def patch_broker_intake_settings(
    body: BrokerIntakeSettingsPatchIn,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.broker_auto_create_from_global = bool(body.broker_auto_create_from_global)
    await db.commit()
    await db.refresh(tenant)
    return BrokerIntakeSettingsOut(broker_auto_create_from_global=bool(tenant.broker_auto_create_from_global))


# Tenant-admin password reset removed: password management remains platform-side.
# Use /api/v1/auth/forgot-password (user-initiated) for now.
# Bulk load/trip wipe is not exposed over HTTP — use app.scripts.dev_purge_loads_and_trips in-container only.
