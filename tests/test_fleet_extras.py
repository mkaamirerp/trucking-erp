"""Fleet (owner 2026-12-16): duplicate warning, status with a reason, yard delete, insurance file. Fabricated data, throwaway DB."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from fastapi import HTTPException
from sqlalchemy import text

from app.schemas.custody import TerminalCreate
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services import fleet_extras, fleet_registration_document as documents, load_custody, trucks as trucks_service
from tests.test_fleet_round2_api import T1, T2, TRUCK_OK, with_db

TRUCK = {**TRUCK_OK, "ownership_type": "company"}


async def _clean(db) -> None:
    for table in ("terminals",):  # audit history is append-only and stays
        await db.execute(text(f"DELETE FROM {table} WHERE tenant_id IN (:a, :b)"), {"a": T1, "b": T2})
    await db.commit()


@with_db
async def test_same_vin_or_plate_is_found_only_in_the_same_company(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK, "registered_owner_name": "Example Haulage Inc."}))
    by_vin = await fleet_extras.find_duplicates(db, T1, "truck", vin=truck.vin.lower(), plate=None)
    assert [(d["id"], d["vin_match"], d["plate_match"]) for d in by_vin] == [(truck.id, True, False)]
    by_plate = await fleet_extras.find_duplicates(db, T1, "truck", vin="OTHERVIN", plate="abc-123")
    assert by_plate[0]["plate_match"] and by_plate[0]["registered_owner_name"] == "Example Haulage Inc."
    assert await fleet_extras.find_duplicates(db, T2, "truck", vin=truck.vin, plate="ABC123") == []
    assert await fleet_extras.find_duplicates(db, T1, "truck", vin=truck.vin, plate=None, exclude_id=truck.id) == []
    assert await fleet_extras.find_duplicates(db, T1, "truck", vin=" ", plate="") == []


@with_db
async def test_status_needs_a_reason_and_keeps_history(db) -> None:
    await _clean(db)
    try:
        truck = await trucks_service.create_truck(db, T1, TruckCreate(**TRUCK))
        truck_id = truck.id
        with pytest.raises(HTTPException) as no_reason:
            await fleet_extras.change_status(db, T1, "truck", truck.id, new_status="in_shop", reason=" ", actor_user_id=1, actor_label="a@b.ca")
        assert no_reason.value.status_code == 422
        await db.rollback()
        await fleet_extras.change_status(db, T1, "truck", truck_id, new_status="in_shop", reason="Brake job", actor_user_id=1, actor_label="a@b.ca")
        [entry] = await fleet_extras.status_history(db, T1, "truck", truck_id)
        assert (entry["from"], entry["to"], entry["reason"], entry["by"]) == ("active", "in_shop", "Brake job", "a@b.ca")
        with pytest.raises(HTTPException) as silent:                       # the edit form cannot change it without a reason
            await trucks_service.update_truck(db, T1, truck_id, TruckUpdate(status="retired"))
        assert silent.value.status_code == 422
    finally:
        await db.rollback()
        await _clean(db)


@with_db
async def test_a_deleted_yard_leaves_the_list_and_frees_its_name(db) -> None:
    await _clean(db)
    try:
        yard = await load_custody.create_terminal(db, T1, TerminalCreate(name="North Yard", city="Cambridge"))
        await load_custody.remove_terminal(db, T1, yard.id)
        await db.commit()
        assert (await load_custody.list_terminals(db, T1, active_only=True)).items == []
        again = await load_custody.create_terminal(db, T1, TerminalCreate(name="North Yard"))
        assert again.id != yard.id
    finally:
        await db.rollback()
        await _clean(db)


@with_db
async def test_insurance_and_registration_files_are_kept_apart(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**TRUCK))
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "PNG")
    png = buf.getvalue()
    await documents.save_registration_document(db, T1, "pytest", "truck", truck.id, png, "policy.png", "insurance")
    assert await documents.latest_registration_document(db, T1, "truck", truck.id) is None
    doc = await documents.latest_document(db, T1, "truck", truck.id, "insurance")
    assert documents.read_document_file(doc, "pytest") == (png, "image/png", "insurance.png")
