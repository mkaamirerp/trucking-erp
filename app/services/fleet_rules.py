"""Shared Fleet rules for trucks and trailers (owner person for owner-operator units)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import PEOPLE_STATUS_ACTIVE, Person


def _field_error(field: str, msg: str) -> HTTPException:
    # Same shape as FastAPI request validation errors so the web form maps it to the field.
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=[{"loc": ["body", field], "msg": msg, "type": "value_error"}],
    )


async def check_unit_number_free(
    db: AsyncSession,
    tenant_id: int,
    model,
    noun: str,
    unit_number: str,
    exclude_id: int | None = None,
    *,
    history_model=None,
    history_fk: str | None = None,
) -> None:
    """A unit number is never used by a second unit: not while the other unit exists (retired included, rows are
    never deleted) and not after it was renamed (its former numbers stay in the history). A unit may take back
    its OWN former number. Compared on the normalized (trimmed, capitals) value."""
    stmt = select(model.status).where(model.tenant_id == tenant_id, func.upper(model.unit_number) == unit_number.upper())
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    existing = (await db.execute(stmt.limit(1))).first()
    if existing is not None:
        if existing[0] == "retired":
            raise _field_error("unit_number", f"Unit number {unit_number} is already used by a retired {noun} and cannot be reused.")
        raise _field_error("unit_number", f"Unit number {unit_number} is already in use.")
    if history_model is None:
        return
    fk = getattr(history_model, history_fk)
    hist = select(history_model.id).where(
        history_model.tenant_id == tenant_id, func.upper(history_model.unit_number) == unit_number.upper()
    )
    if exclude_id is not None:
        hist = hist.where(fk != exclude_id)
    if (await db.execute(hist.limit(1))).first() is not None:
        raise _field_error("unit_number", f"Unit number {unit_number} was already used by another {noun} and cannot be used again.")


VIN_TAKEN = "VIN is already in the database"


async def check_vin_free(db: AsyncSession, tenant_id: int, model, vin: str | None, exclude_id: int | None = None) -> None:
    """VIN is unique per company on trucks and trailers; compared on the capitals value, blank VINs are ignored.
    A badly formed VIN is not checked here (the form only warns about it)."""
    if not vin or not vin.strip():
        return
    stmt = select(model.id).where(model.tenant_id == tenant_id, func.upper(model.vin) == vin.strip().upper())
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    if (await db.execute(stmt.limit(1))).first() is not None:
        raise _field_error("vin", VIN_TAKEN)


async def record_unit_number(
    db: AsyncSession, history_model, history_fk: str, tenant_id: int, unit_id: int | None, unit_number: str, reason: str
) -> None:
    """History row for a unit's number: closes the unit's open row (if any) and opens the new one, half-open
    [effective_from, effective_to) like Fuel expects."""
    now = datetime.now(timezone.utc)
    fk = getattr(history_model, history_fk)
    await db.execute(
        update(history_model)
        .where(history_model.tenant_id == tenant_id, fk == unit_id, history_model.effective_to.is_(None))
        .values(effective_to=now)
    )
    db.add(history_model(**{"tenant_id": tenant_id, history_fk: unit_id, "unit_number": unit_number, "effective_from": now, "reason": reason}))


async def record_ownership(
    db: AsyncSession, history_model, history_fk: str, tenant_id: int, unit_id: int, *,
    ownership_type: str, owner_person_id: int | None, reason: str,
) -> None:
    """Dated ownership row, same open/close pattern as ``record_unit_number``."""
    now = datetime.now(timezone.utc)
    fk = getattr(history_model, history_fk)
    await db.execute(
        update(history_model)
        .where(history_model.tenant_id == tenant_id, fk == unit_id, history_model.effective_to.is_(None))
        .values(effective_to=now)
    )
    db.add(history_model(
        tenant_id=tenant_id, **{history_fk: unit_id}, ownership_type=ownership_type,
        owner_person_id=owner_person_id, effective_from=now, reason=reason,
    ))


def owner_candidate_stmt(tenant_id: int):
    """Active owner-operators: the only people who can be the owner of an owner-operator unit. Roles do not matter
    (GR-6): an owner-operator need not drive, and a company employee who drives does not own a unit."""
    return select(Person).where(
        Person.tenant_id == tenant_id,
        Person.status == PEOPLE_STATUS_ACTIVE,
        Person.employment_relationship_type == "owner_operator",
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
    """owner_operator needs an owner person; any given owner person must be an active owner-operator in this tenant."""
    if ownership_type == "owner_operator" and owner_person_id is None:
        raise _field_error("owner_person_id", "Pick the owner for an owner-operator unit")
    if owner_person_id is not None:
        found = await db.scalar(
            owner_candidate_stmt(tenant_id).where(Person.id == owner_person_id).with_only_columns(Person.id)
        )
        if found is None:
            raise _field_error("owner_person_id", "The owner must be an active owner-operator")
