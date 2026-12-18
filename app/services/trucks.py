"""Truck CRUD service with tenant isolation."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


from app.models.truck_history import TruckOwnershipHistory, TruckUnitNumberHistory
from app.services.fleet_rules import VIN_TAKEN, _field_error, check_owner_person, check_unit_number_free, check_vin_free, record_ownership, record_unit_number

HIST = {"history_model": TruckUnitNumberHistory, "history_fk": "truck_id"}
from app.models.truck import Truck
from app.services.fleet_extras import audit_unit, unit_snapshot
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services.fleet_search import apply_fleet_search
from app.utils.pagination import paginate


async def create_truck(db: AsyncSession, tenant_id: int, payload: TruckCreate, actor=None) -> Truck:
    await check_owner_person(
        db, tenant_id, ownership_type=payload.ownership_type, owner_person_id=payload.owner_person_id
    )
    await check_unit_number_free(db, tenant_id, Truck, "truck", payload.unit_number, **HIST)
    await check_vin_free(db, tenant_id, Truck, payload.vin)
    data = payload.model_dump()
    data["tenant_id"] = tenant_id
    truck = Truck(**data)
    db.add(truck)
    try:
        await db.flush()
        await record_unit_number(db, TruckUnitNumberHistory, "truck_id", tenant_id, truck.id, truck.unit_number, "created")
        await record_ownership(
            db, TruckOwnershipHistory, "truck_id", tenant_id, truck.id,
            ownership_type=truck.ownership_type, owner_person_id=truck.owner_person_id, reason="created",
        )
        await audit_unit(db, tenant_id, "truck", truck, action="created", before=None, actor=actor)
        await db.commit()
        await db.refresh(truck)
        return truck
    except Exception as e:
        await db.rollback()
        if "uq_trucks_tenant_unit_number" in str(e):
            await check_unit_number_free(db, tenant_id, Truck, "truck", payload.unit_number, **HIST)
        if "uq_trucks_tenant_vin" in str(e):
            raise _field_error("vin", VIN_TAKEN) from e
        if "uq_trucks_tenant_unit_number" in str(e) or "uq_trucks_tenant_vin" in str(e):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Unit number or VIN already exists for this tenant",
            ) from e
        raise


async def get_truck(db: AsyncSession, tenant_id: int, truck_id: int) -> Truck | None:
    result = await db.execute(
        select(Truck).where(Truck.id == truck_id, Truck.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def list_trucks(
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
    stmt = select(Truck).where(Truck.tenant_id == tenant_id)

    if status_filter:
        stmt = stmt.where(Truck.status.in_([s.strip().lower() for s in status_filter]))
    if ownership_type:
        stmt = stmt.where(Truck.ownership_type == ownership_type.strip().lower())
    if unit_number:
        stmt = stmt.where(Truck.unit_number.ilike(f"%{unit_number.strip()}%"))
    if vin:
        stmt = stmt.where(Truck.vin == (vin or "").strip().upper())
    if plate_number:
        stmt = stmt.where(Truck.plate_number.ilike(f"%{plate_number.strip()}%"))

    stmt = apply_fleet_search(stmt, Truck, tenant_id, q)
    stmt = stmt.order_by(Truck.id.desc())
    return await paginate(db, stmt, page=page, size=size)


async def update_truck(
    db: AsyncSession, tenant_id: int, truck_id: int, payload: TruckUpdate, actor=None
) -> Truck:
    truck = await get_truck(db, tenant_id, truck_id)
    if not truck:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")

    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] != truck.status:
        raise HTTPException(status_code=422, detail="Change the status from the status button: it needs a reason.")
    if "ownership_type" in data or "owner_person_id" in data:
        await check_owner_person(
            db,
            tenant_id,
            ownership_type=data.get("ownership_type", truck.ownership_type),
            owner_person_id=data.get("owner_person_id", truck.owner_person_id),
        )
    renamed_from = None
    new_number = data.get("unit_number")
    if new_number and new_number.upper() != (truck.unit_number or "").upper():
        await check_unit_number_free(db, tenant_id, Truck, "truck", new_number, exclude_id=truck.id, **HIST)
        renamed_from = truck.unit_number
    if data.get("vin") and data["vin"] != truck.vin:
        await check_vin_free(db, tenant_id, Truck, data["vin"], exclude_id=truck.id)
    ownership_before = (truck.ownership_type, truck.owner_person_id)
    snapshot_before = unit_snapshot(truck)
    for key, value in data.items():
        setattr(truck, key, value)
    if (truck.ownership_type, truck.owner_person_id) != ownership_before:
        await record_ownership(
            db, TruckOwnershipHistory, "truck_id", tenant_id, truck.id,
            ownership_type=truck.ownership_type, owner_person_id=truck.owner_person_id, reason="ownership changed",
        )
    if renamed_from is not None:
        await record_unit_number(db, TruckUnitNumberHistory, "truck_id", tenant_id, truck.id, truck.unit_number, f"renamed from {renamed_from}")

    try:
        await db.flush()
        await audit_unit(db, tenant_id, "truck", truck, action="updated", before=snapshot_before, actor=actor)
        await db.commit()
        await db.refresh(truck)
        return truck
    except Exception as e:
        await db.rollback()
        if "uq_trucks_tenant_unit_number" in str(e) and data.get("unit_number"):
            await check_unit_number_free(db, tenant_id, Truck, "truck", data["unit_number"], exclude_id=truck_id, **HIST)
        if "uq_trucks_tenant_vin" in str(e):
            raise _field_error("vin", VIN_TAKEN) from e
        if "uq_trucks_tenant_unit_number" in str(e) or "uq_trucks_tenant_vin" in str(e):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Unit number or VIN already exists for this tenant",
            ) from e
        raise


STARTER_ASSET_TYPES = ("Sleeper", "Day Cab", "Box Truck", "Straight Truck", "Van", "Pickup Truck", "Flatbed", "Tanker")


async def asset_type_suggestions(db: AsyncSession, tenant_id: int) -> list[str]:
    """Starter types plus every asset type already saved for this company: merged case-insensitively, no duplicates."""
    rows = await db.execute(
        select(Truck.asset_type).where(Truck.tenant_id == tenant_id, Truck.asset_type.is_not(None)).distinct()
    )
    merged: dict[str, str] = {t.lower(): t for t in STARTER_ASSET_TYPES}
    for (value,) in rows.all():
        text = (value or "").strip()
        if text:
            merged.setdefault(text.lower(), text)
    return sorted(merged.values(), key=str.lower)
