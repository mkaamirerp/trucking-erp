"""Fleet audit trail (owner 2026-12-18): truck and trailer add/edit are recorded; Sold is a status."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.tenant_audit_event import AuditEvent
from app.schemas.trailer import TrailerCreate, TrailerUpdate
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services import fleet_extras, trailers as trailers_service, trucks as trucks_service
from tests.test_trucks_trailers import TRAILER_OK
from tests.test_fleet_round2_api import T1, TRUCK_OK, with_db

TRUCK = {**TRUCK_OK, "ownership_type": "company"}


async def _events(db, kind, unit_id):
    rows = await db.scalars(select(AuditEvent).where(AuditEvent.tenant_id == T1, AuditEvent.entity_type == kind,
                                                     AuditEvent.entity_id == str(unit_id)).order_by(AuditEvent.id))
    return list(rows)


@with_db
async def test_truck_add_edit_and_status_are_recorded(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**TRUCK), (7, "dispatcher@example.com"))
    await trucks_service.update_truck(db, T1, truck.id, TruckUpdate(color="Blue"), (7, "dispatcher@example.com"))
    await trucks_service.update_truck(db, T1, truck.id, TruckUpdate(color="Blue"), (7, "dispatcher@example.com"))  # no change
    await fleet_extras.change_status(db, T1, "truck", truck.id, new_status="sold", reason="Sold to a dealer", actor_user_id=7, actor_label="dispatcher@example.com")
    created, edited, status = await _events(db, "truck", truck.id)
    assert (created.action, edited.action, status.action) == ("created", "updated", "status_changed")
    assert edited.changed_fields["color"]["after"] == "Blue" and set(edited.changed_fields) == {"color"}
    assert created.actor_label == "dispatcher@example.com" and status.reason_note == "Sold to a dealer"


@with_db
async def test_trailer_add_and_edit_are_recorded(db) -> None:
    trailer = await trailers_service.create_trailer(db, T1, TrailerCreate(**TRAILER_OK, trailer_type="flatbed"), (7, "a@example.com"))
    await trailers_service.update_trailer(db, T1, trailer.id, TrailerUpdate(make="Manac"), (7, "a@example.com"))
    created, edited = await _events(db, "trailer", trailer.id)
    assert (created.action, edited.action) == ("created", "updated")
    assert edited.changed_fields["make"]["after"] == "Manac"
