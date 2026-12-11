"""Offer routes: HR sends/resends/withdraws; the applicant reads and signs through the emailed link."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import serve_file
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_tenant_subscription_active
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.platform import PlatformTenant
from app.routers.application_onboarding import (
    _get_person_application_admin_for_update_or_404,
    _get_person_application_admin_or_404,
    _hiring_out,
    _require_setup_cards_mode,
    _write_application_audit,
)
from app.services import agreement_document as doc
from app.services import offer

router = APIRouter(prefix="/api/v1/application-onboarding", tags=["offers"])
_APPLICANT = [Depends(require_tenant_subscription_active)]


def _require_admin(user: CurrentUser) -> None:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")


def _base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


@router.post("/applications/{application_id}/offer")
async def send_offer(
    application_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Send the saved pay terms as an agreement. The logged-in sender signs for the company."""
    _require_admin(current_user)
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Send offer")
    tenant = await platform_db.get(PlatformTenant, tenant_id)
    await _write_application_audit(db, app, current_user, action="offer_sent",
                                   context_json={"application_id": application_id})
    await offer.send(db, app, tenant=tenant, sender=current_user.person, sender_user_id=current_user.member_id,
                     base_url=_base_url(request))
    await db.refresh(app)
    return await _hiring_out(db, app)


@router.post("/applications/{application_id}/offer/resend")
async def resend_offer(
    application_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Email a new link for the same offer; the old link stops working."""
    _require_admin(current_user)
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _write_application_audit(db, app, current_user, action="offer_resent",
                                   context_json={"application_id": application_id})
    await offer.resend(db, tenant_id, application_id, base_url=_base_url(request))
    await db.refresh(app)
    return await _hiring_out(db, app)


@router.post("/applications/{application_id}/offer/withdraw")
async def withdraw_offer(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Take the offer back; its link stops working and the pay terms can be edited again."""
    _require_admin(current_user)
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await offer.withdraw(db, tenant_id, application_id, user_id=current_user.member_id)
    await _write_application_audit(db, app, current_user, action="offer_withdrawn",
                                   context_json={"application_id": application_id})
    await db.commit()
    await db.refresh(app)
    return await _hiring_out(db, app)


@router.get("/applications/{application_id}/offer/pdf")
async def offer_pdf(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    _require_admin(current_user)
    await _get_person_application_admin_or_404(db, tenant_id, application_id)
    row = await offer.latest(db, tenant_id, application_id)
    if row is None or not row.unsigned_pdf_key:
        raise HTTPException(status_code=404, detail="No agreement yet")
    tenant = await platform_db.get(PlatformTenant, tenant_id)
    return serve_file(row.signed_pdf_key or row.unsigned_pdf_key, offer.STORAGE_MODULE, tenant_slug=tenant.slug,
                      filename="agreement.pdf", content_type="application/pdf")


@router.get("/applicant/offer", dependencies=_APPLICANT)
async def applicant_offer(
    token: str = Query(...),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    row, _access = await offer.by_token(db, tenant_id, token)
    snap = row.terms_snapshot
    return {
        "status": row.status,
        "company": snap["company"]["legal_name"],
        "name": snap["employee_name"],
        "expires_on": snap["expires_on"],
        "consent_text": doc.CONSENT_TEXT,
    }


@router.get("/applicant/offer/pdf", dependencies=_APPLICANT)
async def applicant_offer_pdf(
    token: str = Query(...),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    row, _access = await offer.by_token(db, tenant_id, token)
    tenant = await platform_db.get(PlatformTenant, tenant_id)
    return serve_file(row.signed_pdf_key or row.unsigned_pdf_key, offer.STORAGE_MODULE, tenant_slug=tenant.slug,
                      filename="agreement.pdf", content_type="application/pdf")


class SignBody(BaseModel):
    signer_name: str = Field(..., max_length=200)
    consent: bool = False


@router.post("/applicant/offer/sign", dependencies=_APPLICANT)
async def applicant_sign_offer(
    body: SignBody,
    request: Request,
    token: str = Query(...),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    tenant = await platform_db.get(PlatformTenant, tenant_id)
    forwarded = (request.headers.get("x-real-ip") or "").strip()
    await offer.sign(db, tenant, token, signer_name=body.signer_name, consent=body.consent,
                     ip_address=forwarded or (request.client.host if request.client else None),
                     user_agent=request.headers.get("user-agent"))
    return {"status": "accepted"}


class DeclineBody(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


@router.post("/applicant/offer/decline", dependencies=_APPLICANT)
async def applicant_decline_offer(
    body: DeclineBody,
    token: str = Query(...),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    await offer.decline(db, tenant_id, token, reason=body.reason)
    return {"status": "declined"}
