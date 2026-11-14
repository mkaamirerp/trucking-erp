"""Shared Fleet rules for trucks and trailers (owner person for owner-operator units)."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import Person


def _field_error(field: str, msg: str) -> HTTPException:
    # Same shape as FastAPI request validation errors so the web form maps it to the field.
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=[{"loc": ["body", field], "msg": msg, "type": "value_error"}],
    )


async def check_owner_person(
    db: AsyncSession,
    tenant_id: int,
    *,
    ownership_type: str | None,
    owner_person_id: int | None,
) -> None:
    """owner_operator needs an owner person; any given owner person must exist in this tenant."""
    if ownership_type == "owner_operator" and owner_person_id is None:
        raise _field_error("owner_person_id", "Pick the owner for an owner-operator unit")
    if owner_person_id is not None:
        found = await db.scalar(
            select(Person.id).where(Person.tenant_id == tenant_id, Person.id == owner_person_id)
        )
        if found is None:
            raise _field_error("owner_person_id", "Owner person not found")
