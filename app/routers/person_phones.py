from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_phone import PersonPhone
from app.schemas.person_phone import PersonPhoneCreate, PersonPhoneRead
from app.dependencies.authz import require_tenant_admin
from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db

router = APIRouter(
    prefix="/person-phones",
    tags=["Person Phones"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[PersonPhoneRead])
async def list_person_phones(
    tenant_id: int = Depends(require_tenant),
    person_id: int | None = None,
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_tenant_db),
):
    stmt = select(PersonPhone).where(PersonPhone.tenant_id == tenant_id)

    if person_id is not None:
        stmt = stmt.where(PersonPhone.person_id == person_id)

    if not include_inactive:
        stmt = stmt.where(PersonPhone.is_active.is_(True))

    stmt = stmt.order_by(PersonPhone.id.asc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=PersonPhoneRead, dependencies=[Depends(require_tenant_admin)])
async def create_person_phone(
    payload: PersonPhoneCreate,
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    phone = PersonPhone(**payload.model_dump(), tenant_id=tenant_id)
    db.add(phone)
    await db.commit()
    await db.refresh(phone)
    return phone


@router.delete("/{phone_id}", response_model=PersonPhoneRead, dependencies=[Depends(require_tenant_admin)])
async def deactivate_person_phone(
    phone_id: int,
    tenant_id: int = Depends(require_tenant),
    reason: str | None = None,
    db: AsyncSession = Depends(get_tenant_db),
):
    res = await db.execute(
        select(PersonPhone).where(PersonPhone.id == phone_id, PersonPhone.tenant_id == tenant_id)
    )
    phone = res.scalar_one_or_none()
    if not phone:
        raise HTTPException(status_code=404, detail="Person phone not found")

    if not phone.is_active:
        return phone  # idempotent

    phone.is_active = False
    phone.deactivated_at = datetime.now(timezone.utc)
    phone.deactivated_reason = (reason or "Deactivated").strip()[:255]

    await db.commit()
    await db.refresh(phone)
    return phone


@router.post(
    "/{phone_id}/reactivate", response_model=PersonPhoneRead, dependencies=[Depends(require_tenant_admin)]
)
async def reactivate_person_phone(
    phone_id: int,
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    res = await db.execute(
        select(PersonPhone).where(PersonPhone.id == phone_id, PersonPhone.tenant_id == tenant_id)
    )
    phone = res.scalar_one_or_none()
    if not phone:
        raise HTTPException(status_code=404, detail="Person phone not found")

    phone.is_active = True
    phone.deactivated_at = None
    phone.deactivated_reason = None

    await db.commit()
    await db.refresh(phone)
    return phone
