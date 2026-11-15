"""Shared Fleet rules for trucks and trailers (owner person for owner-operator units)."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.person import PEOPLE_STATUS_ACTIVE, Person, PersonRole

# A driver is a person with an active DRIVER role (person_roles) and an active drivers row linked by person_id.
DRIVER_ROLE_CODE = "DRIVER"


def _field_error(field: str, msg: str) -> HTTPException:
    # Same shape as FastAPI request validation errors so the web form maps it to the field.
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=[{"loc": ["body", field], "msg": msg, "type": "value_error"}],
    )


async def check_unit_number_free(
    db: AsyncSession, tenant_id: int, model, noun: str, unit_number: str, exclude_id: int | None = None
) -> None:
    """A truck or trailer number is never reused, even after the unit is Retired (rows are never deleted)."""
    stmt = select(model.status).where(model.tenant_id == tenant_id, model.unit_number == unit_number)
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    existing = (await db.execute(stmt.limit(1))).first()
    if existing is None:
        return
    if existing[0] == "retired":
        raise _field_error("unit_number", f"Unit number {unit_number} is already used by a retired {noun} and cannot be reused.")
    raise _field_error("unit_number", f"Unit number {unit_number} is already in use.")


def owner_candidate_stmt(tenant_id: int):
    """Active drivers (as people): the only people who can be the owner of an owner-operator unit."""
    return (
        select(Person)
        .join(Driver, (Driver.tenant_id == Person.tenant_id) & (Driver.person_id == Person.id))
        .where(
            Person.tenant_id == tenant_id,
            Person.status == PEOPLE_STATUS_ACTIVE,
            Driver.is_active.is_(True),
            exists(
                select(1).where(
                    PersonRole.tenant_id == Person.tenant_id,
                    PersonRole.person_id == Person.id,
                    PersonRole.is_active.is_(True),
                    func.upper(PersonRole.role_code) == DRIVER_ROLE_CODE,
                )
            ),
        )
    )


async def list_owner_candidates(db: AsyncSession, tenant_id: int) -> list[Person]:
    stmt = owner_candidate_stmt(tenant_id).order_by(Person.last_name, Person.first_name).limit(500)
    return list((await db.execute(stmt)).scalars().unique().all())


async def check_owner_person(
    db: AsyncSession,
    tenant_id: int,
    *,
    ownership_type: str | None,
    owner_person_id: int | None,
) -> None:
    """owner_operator needs an owner person; any given owner person must be a driver in this tenant."""
    if ownership_type == "owner_operator" and owner_person_id is None:
        raise _field_error("owner_person_id", "Pick the owner for an owner-operator unit")
    if owner_person_id is not None:
        found = await db.scalar(
            owner_candidate_stmt(tenant_id).where(Person.id == owner_person_id).with_only_columns(Person.id)
        )
        if found is None:
            raise _field_error("owner_person_id", "The owner must be an active driver")
