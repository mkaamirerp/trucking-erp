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
from app.models.platform import (
    PlatformCompanyProfile,
    PlatformTenant,
    PlatformTenantMember,
    PlatformUser,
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


class PersonSetupUiModeOut(BaseModel):
    person_setup_ui_mode: str


class PersonSetupUiModePatch(BaseModel):
    """Admin write: only allowed enum values (422 from FastAPI if not exact)."""

    person_setup_ui_mode: Literal["combined", "segmented"]


def _has_full_address(addr: dict) -> bool:
    if not addr or not isinstance(addr, dict):
        return False
    required = ("street", "city", "region", "postal", "country")
    return all(addr.get(k) for k in required)


def _canonical_completeness(profile: PlatformCompanyProfile | None) -> tuple[bool, bool, bool, bool]:
    """Returns (has_address, has_phone, has_email, is_document_ready)."""
    if not profile:
        return False, False, False, False
    has_addr = all(
        bool((getattr(profile, f"address_{k}", None) or "").strip())
        for k in ("street", "city", "region", "postal", "country")
    )
    has_phone = bool((profile.company_phone or "").strip())
    has_email = bool((profile.company_email or "").strip())
    has_legal = bool((profile.legal_name or "").strip())
    doc_ready = has_legal and has_addr and has_phone and has_email
    return has_addr, has_phone, has_email, doc_ready


@router.get("/company-profile", response_model=CompanyProfileOut)
async def get_company_profile(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get tenant company profile. Canonical from platform_company_profiles; fallback for admin UI only."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")

    tenant = await db.scalar(
        select(PlatformTenant)
        .options(
            selectinload(PlatformTenant.company_profile),
            selectinload(PlatformTenant.onboarding_payload),
            selectinload(PlatformTenant.members).selectinload(PlatformTenantMember.platform_user),
        )
        .where(PlatformTenant.id == tenant_id)
    )
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    profile: PlatformCompanyProfile | None = tenant.company_profile
    payload_for_fallback = None

    # Repair: if profile missing but payload has full address, create profile from payload
    if profile is None and tenant.onboarding_payload and tenant.onboarding_payload.payload_json:
        pj = tenant.onboarding_payload.payload_json
        addr = pj.get("address") or {}
        if _has_full_address(addr):
            legal = (pj.get("company_legal_name") or tenant.name or "").strip() or tenant.name
            profile = PlatformCompanyProfile(
                tenant_id=tenant_id,
                legal_name=legal,
                address_street=(addr.get("street") or "").strip() or "",
                address_city=(addr.get("city") or "").strip() or "",
                address_region=(addr.get("region") or "").strip() or "",
                address_postal=(addr.get("postal") or "").strip() or "",
                address_country=(addr.get("country") or "").strip().upper() or "US",
                company_phone=(pj.get("phone") or "").strip() or None,
                company_email=(pj.get("email") or "").strip().lower() or None,
                setup_completed_at=None,
            )
            db.add(profile)
            await db.commit()
            await db.refresh(profile)
            # New profile rows change load-parser tenant_identity_exclusion.
            invalidate_load_parser_tenant_identity_cache(tenant_id)
        else:
            payload_for_fallback = pj
    elif profile is None and tenant.onboarding_payload and tenant.onboarding_payload.payload_json:
        payload_for_fallback = tenant.onboarding_payload.payload_json

    # Canonical: from profile only (never owner or payload)
    canonical_phone = (profile.company_phone or "").strip() or None if profile else None
    canonical_email = (profile.company_email or "").strip().lower() or None if profile else None
    has_addr, has_phone, has_email, doc_ready = _canonical_completeness(profile)

    # Fallback: for admin UI display only (owner or payload)
    display_phone = canonical_phone
    display_email = canonical_email
    phone_is_fallback = False
    email_is_fallback = False
    address_is_fallback = False

    if not canonical_phone or not canonical_email or (profile is None and payload_for_fallback):
        owner = next(
            (m.platform_user for m in (tenant.members or []) if m.role in ("TENANT_OWNER", "TENANT_ADMIN")),
            None,
        )
        if not canonical_phone:
            display_phone = owner.phone if owner else (payload_for_fallback or {}).get("phone") or None
            phone_is_fallback = bool(display_phone)
        if not canonical_email:
            display_email = owner.email if owner else (payload_for_fallback or {}).get("email") or None
            email_is_fallback = bool(display_email)

    # Address: canonical from profile, or fallback from payload
    if profile:
        legal_name = profile.legal_name
        street = profile.address_street
        city = profile.address_city
        region = profile.address_region
        postal = profile.address_postal
        country = profile.address_country
        address_is_fallback = False
    elif payload_for_fallback:
        addr = payload_for_fallback.get("address") or {}
        legal_name = (payload_for_fallback.get("company_legal_name") or tenant.name or "").strip() or None
        street = (addr.get("street") or "").strip() or None
        city = (addr.get("city") or "").strip() or None
        region = (addr.get("region") or "").strip() or None
        postal = (addr.get("postal") or "").strip() or None
        country = (addr.get("country") or "").strip().upper() or None
        address_is_fallback = bool(street or city or region or postal or country)
    else:
        legal_name = street = city = region = postal = country = None

    return CompanyProfileOut(
        tenant_name=tenant.name,
        slug=tenant.slug,
        timezone=tenant.timezone or "America/Toronto",
        base_currency=tenant.base_currency or "USD",
        country_code=tenant.country_code,
        legal_name=legal_name,
        street=street,
        city=city,
        region=region,
        postal=postal,
        country=country,
        company_phone=display_phone,
        company_email=display_email,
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
        company_phone_is_fallback=phone_is_fallback,
        company_email_is_fallback=email_is_fallback,
        address_is_fallback=address_is_fallback,
        person_setup_ui_mode=normalize_person_setup_ui_mode(getattr(tenant, "person_setup_ui_mode", None)),
        doc_request_link_expiry_days=int(getattr(tenant, "doc_request_link_expiry_days", None) or 21),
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
