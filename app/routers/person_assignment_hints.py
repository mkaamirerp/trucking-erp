"""Assignment hints keyed by Person (rename sheet row 5): suggest truck/trailer for a person via the shared
equipment assignment policy."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.person import Person
from app.schemas.dispatch_hints import PersonAssignmentHintsOut
from app.services.equipment_assignment_context import (
    assignment_suggestion_to_hints,
    suggest_assignment_for_person,
)

router = APIRouter(prefix="/people", tags=["People"])


@router.get("/{person_id}/assignment-hints", response_model=PersonAssignmentHintsOut)
async def get_person_assignment_hints(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Suggest truck/trailer for a Person via the shared equipment assignment policy."""
    found = await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    suggestion = await suggest_assignment_for_person(db, tenant_id, person_id)
    return PersonAssignmentHintsOut(**assignment_suggestion_to_hints(suggestion, anchor_person_id=person_id))
