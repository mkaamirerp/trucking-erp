"""Phase 3A: admin API for person_work_details (person-centered, tenant-safe)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.person_work_details import PersonWorkDetails
from app.models.person import Person
from app.schemas.person_work_details import PersonWorkDetailsOut, PersonWorkDetailsWrite

router = APIRouter(
    prefix="/person-work-details",
    tags=["person-work-details"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


@router.get("/{person_id}", response_model=PersonWorkDetailsOut)
async def get_person_work_details(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")

    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id)
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    row = await db.scalar(
        select(PersonWorkDetails).where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver extension not found")
    return row


@router.put("/{person_id}", response_model=PersonWorkDetailsOut)
async def upsert_person_work_details(
    person_id: int,
    payload: PersonWorkDetailsWrite,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")

    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id)
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    row = await db.scalar(
        select(PersonWorkDetails).where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person_id,
        )
    )
    data = payload.model_dump()
    if row is None:
        row = PersonWorkDetails(
            tenant_id=tenant_id,
            person_id=person_id,
            **data,
        )
        db.add(row)
    else:
        for k, v in data.items():
            setattr(row, k, v)

    await db.commit()
    await db.refresh(row)
    return row
