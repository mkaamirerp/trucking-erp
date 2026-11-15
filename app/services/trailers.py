"""Trailer CRUD service with tenant isolation."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trailer_history import TrailerUnitNumberHistory
from app.services.fleet_rules import _field_error, check_owner_person, check_unit_number_free, record_unit_number

HIST = {"history_model": TrailerUnitNumberHistory, "history_fk": "trailer_id"}
VIN_TAKEN = "VIN is already in the database"
from app.models.trailer import Trailer
from app.schemas.trailer import TrailerCreate, TrailerUpdate
from app.services.fleet_search import apply_fleet_search
from app.utils.pagination import paginate


async def _check_vin_free(db: AsyncSession, tenant_id: int, vin: str | None, exclude_id: int | None = None) -> None:
    """Trailer VIN is unique per company (like trucks); compared on the normalized value, blank VINs are ignored."""
    if not vin or not vin.strip():
        return
    stmt = select(Trailer.id).where(Trailer.tenant_id == tenant_id, func.upper(Trailer.vin) == vin.strip().upper())
    if exclude_id is not None:
        stmt = stmt.where(Trailer.id != exclude_id)
    if (await db.execute(stmt.limit(1))).first() is not None:
        raise _field_error("vin", VIN_TAKEN)


async def create_trailer(db: AsyncSession, tenant_id: int, payload: TrailerCreate) -> Trailer:
    await check_owner_person(
        db, tenant_id, ownership_type=payload.ownership_type, owner_person_id=payload.owner_person_id
    )
    data = payload.model_dump()
    if data.get("vin"):
        data["vin"] = (data["vin"] or "").strip().upper()
    data["tenant_id"] = tenant_id
    await check_unit_number_free(db, tenant_id, Trailer, "trailer", payload.unit_number, **HIST)
    await _check_vin_free(db, tenant_id, data.get("vin"))
    trailer = Trailer(**data)
    db.add(trailer)
    try:
        await db.flush()
        await record_unit_number(db, TrailerUnitNumberHistory, "trailer_id", tenant_id, trailer.id, trailer.unit_number, "created")
        await db.commit()
        await db.refresh(trailer)
        return trailer
    except Exception as e:
        await db.rollback()
        if "uq_trailers_tenant_unit_number" in str(e):
            await check_unit_number_free(db, tenant_id, Trailer, "trailer", payload.unit_number, **HIST)
        if "uq_trailers_tenant_vin" in str(e):
            raise _field_error("vin", VIN_TAKEN) from e
        if "uq_trailers_tenant_unit_number" in str(e) or "uq_trailers_tenant_vin" in str(e):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Unit number or VIN (when provided) already exists for this tenant",
            ) from e
        raise


async def get_trailer(db: AsyncSession, tenant_id: int, trailer_id: int) -> Trailer | None:
    result = await db.execute(
        select(Trailer).where(Trailer.id == trailer_id, Trailer.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def list_trailers(
    db: AsyncSession,
    tenant_id: int,
    *,
    status_filter: list[str] | None = None,
    ownership_type: str | None = None,
    unit_number: str | None = None,
    vin: str | None = None,
    plate_number: str | None = None,
    q: str | None = None,
    page: int = 1,
    size: int = 25,
) -> dict:
    stmt = select(Trailer).where(Trailer.tenant_id == tenant_id)

    if status_filter:
        stmt = stmt.where(Trailer.status.in_([s.strip().lower() for s in status_filter]))
    if ownership_type:
        stmt = stmt.where(Trailer.ownership_type == ownership_type.strip().lower())
    if unit_number:
        stmt = stmt.where(Trailer.unit_number.ilike(f"%{unit_number.strip()}%"))
    if vin:
        stmt = stmt.where(Trailer.vin == (vin or "").strip().upper())
    if plate_number:
        stmt = stmt.where(Trailer.plate_number.ilike(f"%{plate_number.strip()}%"))

    stmt = apply_fleet_search(stmt, Trailer, tenant_id, q)
    stmt = stmt.order_by(Trailer.id.desc())
    return await paginate(db, stmt, page=page, size=size)


async def update_trailer(
    db: AsyncSession, tenant_id: int, trailer_id: int, payload: TrailerUpdate
) -> Trailer:
    trailer = await get_trailer(db, tenant_id, trailer_id)
    if not trailer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trailer not found")

    data = payload.model_dump(exclude_unset=True)
    if "ownership_type" in data or "owner_person_id" in data:
        await check_owner_person(
            db,
            tenant_id,
            ownership_type=data.get("ownership_type", trailer.ownership_type),
            owner_person_id=data.get("owner_person_id", trailer.owner_person_id),
        )
    if data.get("vin") is not None and data["vin"]:
        data["vin"] = data["vin"].strip().upper()
    renamed_from = None
    new_number = data.get("unit_number")
    if new_number and new_number.upper() != (trailer.unit_number or "").upper():
        await check_unit_number_free(db, tenant_id, Trailer, "trailer", new_number, exclude_id=trailer.id, **HIST)
        renamed_from = trailer.unit_number
    if data.get("vin") and data["vin"] != trailer.vin:
        await _check_vin_free(db, tenant_id, data["vin"], exclude_id=trailer.id)
    for key, value in data.items():
        setattr(trailer, key, value)
    if renamed_from is not None:
        await record_unit_number(db, TrailerUnitNumberHistory, "trailer_id", tenant_id, trailer.id, trailer.unit_number, f"renamed from {renamed_from}")
    if data.get("trailer_type") and data["trailer_type"] != "reefer":
        trailer.reefer_make = None
        trailer.reefer_model = None
        trailer.reefer_serial = None

    try:
        await db.commit()
        await db.refresh(trailer)
        return trailer
    except Exception as e:
        await db.rollback()
        if "uq_trailers_tenant_unit_number" in str(e) and data.get("unit_number"):
            await check_unit_number_free(db, tenant_id, Trailer, "trailer", data["unit_number"], exclude_id=trailer_id, **HIST)
        if "uq_trailers_tenant_vin" in str(e):
            raise _field_error("vin", VIN_TAKEN) from e
        if "uq_trailers_tenant_unit_number" in str(e) or "uq_trailers_tenant_vin" in str(e):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Unit number or VIN (when provided) already exists for this tenant",
            ) from e
        raise
