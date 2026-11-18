"""Assignment hints keyed by Person (rename sheet row 5): the Person is the assignee; the legacy operational
``drivers`` row is looked up only to reuse the equipment policy until the equipment module (row 5 module 2)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.driver import Driver
from app.models.person import Person
from app.schemas.dispatch_hints import DriverAssignmentHintsOut
from app.services.equipment_assignment_context import (
    assignment_suggestion_to_hints,
    suggest_assignment_for_driver,
)

router = APIRouter(prefix="/people", tags=["People"])


@router.get("/{person_id}/assignment-hints", response_model=DriverAssignmentHintsOut)
async def get_person_assignment_hints(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Suggest truck/trailer for a Person via the shared equipment assignment policy."""
    person = await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    driver_id = await db.scalar(
        select(Driver.id)
        .where(Driver.tenant_id == tenant_id, Driver.person_id == person_id)
        .order_by(Driver.is_active.desc(), Driver.id.asc())
        .limit(1)
    )
    if driver_id is None:
        return DriverAssignmentHintsOut(person_id=person_id)
    suggestion = await suggest_assignment_for_driver(db, tenant_id, int(driver_id))
    payload = assignment_suggestion_to_hints(suggestion, anchor_driver_id=int(driver_id))
    payload["person_id"] = person_id
    return DriverAssignmentHintsOut(**payload)
