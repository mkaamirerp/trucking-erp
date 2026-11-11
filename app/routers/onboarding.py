# LEGACY_ONBOARDING_2026Q1
# This module belongs to the old existing-driver flow (Driver + DriverDocument).
# It is NOT the source for new driver application onboarding or review work.

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.people_document import PeopleDocument
from app.models.person import DriverProfile, Person
from app.schemas.people_workspace import PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE
from app.services.person_credentials import upsert_credentials_from_people_patch
from app.services.people_workspace import sync_driver_profile_license_from_person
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

    # People-linked drivers: write licence scalars on ``people`` (SoT), mirror to ``driver_profiles``.
    resp_license_number = payload.license_number
    resp_license_class = payload.license_class
    resp_license_expiry = payload.license_expiry_date
    if driver.person_id is not None:
        person = await db.scalar(
            select(Person)
            .where(Person.tenant_id == tenant_id, Person.id == driver.person_id)
            .with_for_update()
        )
        if person is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked person not found",
            )
        licence_patch: dict = {
            "driver_license_number": payload.license_number,
            "license_expiry": payload.license_expiry_date,
            "license_issuing_country": issuing_country,
        }
        if payload.issuing_region:
            licence_patch["license_region"] = payload.issuing_region
        if payload.license_class:
            licence_patch["cdl_class"] = payload.license_class
        if payload.license_issue_date:
            licence_patch["license_issue_date"] = payload.license_issue_date
        await upsert_credentials_from_people_patch(
            db,
            tenant_id=tenant_id,
            person_id=int(person.id),
            patch=licence_patch,
        )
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
        await sync_driver_profile_license_from_person(
            db,
            tenant_id=tenant_id,
            person=person,
            changed_keys=set(PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE),
        )
        resp_license_number = payload.license_number
        resp_license_class = payload.license_class
        resp_license_expiry = payload.license_expiry_date

    # Optionally enforce single current DRIVER_LICENSE: deactivate others
    await db.execute(
        update(PeopleDocument)
        .where(
            PeopleDocument.person_id == driver.person_id,
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.doc_type == "DRIVER_LICENSE",
            PeopleDocument.is_current.is_(True),
        )
        .values(is_current=False)
    )

    doc = PeopleDocument(
        person_id=int(driver.person_id),
        tenant_id=tenant_id,
        doc_type="DRIVER_LICENSE",
        doc_subtype=payload.license_class,
        issuing_country_snapshot=issuing_country,
        title="Driver License",
        document_date=payload.license_issue_date,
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
