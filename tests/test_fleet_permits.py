"""Fleet Permits & Compliance (owner 2026-12-18)."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models.tenant_audit_event import AuditEvent
from app.schemas.trailer import TrailerCreate
from app.schemas.truck import TruckCreate
from app.services import fleet_permits, trailers as trailers_service, trucks as trucks_service
from tests.test_fleet_round2_api import T1, TRAILER_OK, TRUCK_OK, with_db

ACTOR = (7, "dispatcher@example.com")


@with_db
async def test_starting_types_differ_for_truck_and_trailer_and_every_row_has_an_id(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "ownership_type": "company"}))
    trailer = await trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER_OK, "ownership_type": "company"}, trailer_type="flatbed"))
    t = await fleet_permits.list_permits(db, T1, "truck", truck.id)
    r = await fleet_permits.list_permits(db, T1, "trailer", trailer.id)
    assert [p["permit_type"] for p in t] == ["Plate sticker", "Annual safety (CVIP)", "Emissions", "NY HUT decal", "IFTA decal", "IRP cab card"]
    assert [p["permit_type"] for p in r] == ["Plate sticker", "Annual safety (CVIP)"]
    assert all(p["id"] and p["expiry_date"] is None and p["starting"] for p in t + r)
    assert [p["id"] for p in await fleet_permits.list_permits(db, T1, "truck", truck.id)] == [p["id"] for p in t]  # idempotent


@with_db
async def test_save_sets_dates_adds_a_custom_type_and_is_audited_only_when_something_changed(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "ownership_type": "company"}))
    out = await fleet_permits.save_permits(db, T1, "truck", truck.id,
        [("Plate sticker", date(2027, 1, 31)), ("oversize permit", None), ("Emissions", None)], truck.unit_number, ACTOR)
    by = {p["permit_type"]: p for p in out}
    assert by["Plate sticker"]["expiry_date"] == "2027-01-31" and not by["oversize permit"]["starting"]
    again = await fleet_permits.save_permits(db, T1, "truck", truck.id, [("PLATE STICKER", date(2027, 1, 31))], truck.unit_number, ACTOR)
    assert len(again) == len(out)  # case-insensitive: same row
    events = list(await db.scalars(select(AuditEvent).where(AuditEvent.tenant_id == T1, AuditEvent.entity_type == "truck",
                                                           AuditEvent.entity_id == str(truck.id), AuditEvent.action == "permit_updated")))
    assert len(events) == 1
    assert events[0].changed_fields["permit: Plate sticker"] == {"before": None, "after": "2027-01-31"}
    with pytest.raises(HTTPException):
        await fleet_permits.save_permits(db, T1, "truck", truck.id, [("Emissions", None), ("emissions", None)], truck.unit_number, ACTOR)
    await db.rollback()


@with_db
async def test_a_permit_file_type_only_resolves_for_its_own_unit(db) -> None:
    a = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "ownership_type": "company"}))
    b = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "ownership_type": "company", "unit_number": "502", "vin": "1HGBH41JXMN109187", "plate_number": "ZZ99"}))
    pid = (await fleet_permits.list_permits(db, T1, "truck", a.id))[0]["id"]
    assert (await fleet_permits.permit_of_doc_type(db, T1, "truck", a.id, f"permit_{pid}")).id == pid
    assert await fleet_permits.permit_of_doc_type(db, T1, "truck", b.id, f"permit_{pid}") is None
    assert await fleet_permits.permit_of_doc_type(db, T1, "trailer", a.id, f"permit_{pid}") is None
    assert await fleet_permits.permit_of_doc_type(db, T1, "truck", a.id, "permit_x") is None


def test_permits_routes_are_authz_bound_for_trucks_and_trailers() -> None:
    from app.main import app

    paths = {(m, r.path) for r in app.routes if hasattr(r, "methods") for m in r.methods}
    for kind in ("trucks", "trailers"):
        assert ("GET", f"/api/v1/{kind}/{{unit_id}}/permits") in paths
        assert ("PUT", f"/api/v1/{kind}/{{unit_id}}/permits") in paths
