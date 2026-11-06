# LEGACY_ONBOARDING_2026Q1
# This module belongs to the old existing-driver flow (Driver + DriverDocument).
# It is NOT the source for new driver application onboarding or review work.

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.driver_document import DriverDocument
from app.models.person import DriverProfile
from app.dependencies.authz import require_tenant_admin
from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.schemas.onboarding import (
    DriverLicenseOCRRequest,
    DriverLicenseOCRResponse,
    DriverLicenseConfirmRequest,
    DriverLicenseConfirmResponse,
)

router = APIRouter(
    prefix="/api/v1/onboarding",
    tags=["Onboarding"],
    dependencies=[Depends(get_current_user)],
)


@router.post("/driver-license/ocr", response_model=DriverLicenseOCRResponse)
async def driver_license_ocr(
    _: DriverLicenseOCRRequest,
    tenant_id: int = Depends(require_tenant),
):
    # Placeholder: return empty suggestions; frontend can still integrate contract
    _ = tenant_id
    return DriverLicenseOCRResponse(suggestions={})


@router.post(
    "/driver-license/confirm",
    response_model=DriverLicenseConfirmResponse,
    dependencies=[Depends(require_tenant_admin)],
)
async def driver_license_confirm(
    payload: DriverLicenseConfirmRequest,
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    driver = await db.scalar(select(Driver).where(Driver.id == payload.driver_id, Driver.tenant_id == tenant_id))
    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

    issuing_country = payload.issuing_country.upper()
    if not payload.license_number or not payload.license_expiry_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="license_number and license_expiry_date are required",
        )

    # D2: licence facts live on ``driver_profiles`` when the roster row is People-linked (not on ``drivers``).
    resp_license_number = payload.license_number
    resp_license_class = payload.license_class
    resp_license_expiry = payload.license_expiry_date
    if driver.person_id is not None:
        prof = await db.scalar(
            select(DriverProfile)
            .where(
                DriverProfile.tenant_id == tenant_id,
                DriverProfile.person_id == driver.person_id,
            )
            .with_for_update()
        )
        if prof is None:
            prof = DriverProfile(
                tenant_id=tenant_id,
                person_id=int(driver.person_id),
                is_active=True,
            )
            db.add(prof)
        prof.license_number = payload.license_number
        prof.license_region = payload.issuing_region
        prof.license_expiry = payload.license_expiry_date
        resp_license_number = prof.license_number
        resp_license_class = payload.license_class
        resp_license_expiry = prof.license_expiry

    # Optionally enforce single current DRIVER_LICENSE: deactivate others
    await db.execute(
        update(DriverDocument)
        .where(
            DriverDocument.driver_id == payload.driver_id,
            DriverDocument.tenant_id == tenant_id,
            DriverDocument.doc_type == "DRIVER_LICENSE",
            DriverDocument.is_current.is_(True),
        )
        .values(is_current=False)
    )

    doc = DriverDocument(
        driver_id=payload.driver_id,
        tenant_id=tenant_id,
        doc_type="DRIVER_LICENSE",
        doc_subtype=payload.license_class,
        issuing_country_snapshot=issuing_country,
        title="Driver License",
        issue_date=payload.license_issue_date,
        expiry_date=payload.license_expiry_date,
        status="ACTIVE",
        notes=payload.notes or payload.raw_ocr_text,
        is_current=True,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    await db.refresh(driver)

    return DriverLicenseConfirmResponse(
        driver_id=driver.id,
        document_id=doc.id,
        doc_type=doc.doc_type,
        license_number=resp_license_number,
        license_class=resp_license_class,
        license_expiry_date=resp_license_expiry,
        issuing_country=issuing_country,
    )
