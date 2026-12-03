"""Fleet step 1: mandatory fields, rental, owner person, edit-not-blank, odometer rule (trucks + trailers)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.schemas.trailer import TrailerCreate, TrailerResponse, TrailerUpdate
from app.schemas.truck import TruckCreate, TruckResponse, TruckUpdate
from app.services import trailers as trailers_service
from app.services import trucks as trucks_service

TRUCK_OK = dict(
    ownership_type="company", unit_number="101", vin="1HGBH41JXMN109186",
    plate_number="ABC123", plate_region="ON", year=2020, make="Kenworth",
)
TRAILER_OK = {**TRUCK_OK, "unit_number": "T01"}
MANDATORY = ["ownership_type", "unit_number", "vin", "plate_number", "plate_region", "year", "make"]
CASES = [(TruckCreate, TRUCK_OK), (TrailerCreate, TRAILER_OK)]
IDS = ["truck", "trailer"]


@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_create_with_all_mandatory_ok(cls, ok) -> None:
    assert cls(**ok).make == ok["make"]


@pytest.mark.parametrize("field", MANDATORY)
@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_create_needs_each_mandatory_field(cls, ok, field) -> None:
    missing = {k: v for k, v in ok.items() if k != field}
    with pytest.raises(ValidationError) as exc:
        cls(**missing)
    assert field in {e["loc"][0] for e in exc.value.errors()}


@pytest.mark.parametrize("field", ["unit_number", "vin", "plate_number", "plate_region", "make"])
@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_create_blank_text_rejected(cls, ok, field) -> None:
    with pytest.raises(ValidationError):
        cls(**{**ok, field: "   "})


@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_ownership_type_has_no_silent_default(cls, ok) -> None:
    with pytest.raises(ValidationError):
        cls(**{k: v for k, v in ok.items() if k != "ownership_type"})


@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_rental_accepted(cls, ok) -> None:
    assert cls(**{**ok, "ownership_type": "rental"}).ownership_type == "rental"


@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_bad_ownership_type_rejected(cls, ok) -> None:
    with pytest.raises(ValidationError):
        cls(**{**ok, "ownership_type": "borrowed"})


@pytest.mark.parametrize("cls,ok", CASES, ids=IDS)
def test_vin_not_17_chars_is_not_rejected_by_server(cls, ok) -> None:
    assert cls(**{**ok, "vin": "short1"}).vin == "SHORT1"


def test_legacy_rows_still_serialize() -> None:
    now = datetime.now(timezone.utc)
    base = dict(id=1, tenant_id=1, unit_number="9", created_at=now, updated_at=now)
    t = TruckResponse(vin="V1", ownership_type="leased", **base)
    assert t.plate_number is None and t.make is None
    tr = TrailerResponse(ownership_type="company", **base)
    assert tr.vin is None and tr.year is None


# --- edit cannot blank a mandatory field ---


@pytest.mark.parametrize("field", MANDATORY)
@pytest.mark.parametrize("cls", [TruckUpdate, TrailerUpdate], ids=IDS)
def test_edit_cannot_blank_mandatory(cls, field) -> None:
    for blank in (None, "", "  "):
        with pytest.raises(ValidationError):
            cls(**{field: blank})


@pytest.mark.parametrize("cls", [TruckUpdate, TrailerUpdate], ids=IDS)
def test_edit_without_mandatory_fields_ok(cls) -> None:
    assert cls(notes="x").notes == "x"


@pytest.mark.parametrize("cls", [TruckUpdate, TrailerUpdate], ids=IDS)
def test_edit_can_change_to_rental(cls) -> None:
    assert cls(ownership_type="rental").ownership_type == "rental"


# --- odometer rule (truck) ---


@pytest.mark.parametrize("cls,extra", [(TruckCreate, TRUCK_OK), (TruckUpdate, {})], ids=["create", "update"])
def test_odometer_last_updated_needs_current(cls, extra) -> None:
    with pytest.raises(ValidationError) as exc:
        cls(**extra, odometer_last_updated=datetime.now(timezone.utc))
    err = exc.value.errors()[0]
    assert err["loc"] == ("odometer_last_updated",)
    assert "Enter the current odometer, or clear the last-updated time" in err["msg"]


def test_odometer_with_current_ok() -> None:
    t = TruckCreate(**TRUCK_OK, current_odometer=100, odometer_last_updated=datetime.now(timezone.utc))
    assert t.current_odometer == 100


# --- owner person (service layer, mocked db) ---


def _db(person_found: bool):
    db = AsyncMock()
    db.add = MagicMock()
    db.scalar = AsyncMock(return_value=7 if person_found else None)
    db.execute = AsyncMock(return_value=MagicMock(first=MagicMock(return_value=None)))  # no unit already has this number
    return db


def _field_of(exc: HTTPException) -> str:
    return exc.detail[0]["loc"][-1]


@pytest.mark.parametrize(
    "create,cls,ok,svc",
    [("create_truck", TruckCreate, TRUCK_OK, trucks_service), ("create_trailer", TrailerCreate, TRAILER_OK, trailers_service)],
    ids=IDS,
)
def test_owner_operator_needs_owner_person(create, cls, ok, svc) -> None:
    payload = cls(**{**ok, "ownership_type": "owner_operator"})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(getattr(svc, create)(_db(True), 1, payload))
    assert exc.value.status_code == 422 and _field_of(exc.value) == "owner_person_id"


@pytest.mark.parametrize(
    "create,cls,ok,svc",
    [("create_truck", TruckCreate, TRUCK_OK, trucks_service), ("create_trailer", TrailerCreate, TRAILER_OK, trailers_service)],
    ids=IDS,
)
def test_owner_person_must_exist_and_is_saved(create, cls, ok, svc) -> None:
    payload = cls(**{**ok, "ownership_type": "owner_operator", "owner_person_id": 7})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(getattr(svc, create)(_db(False), 1, payload))
    assert _field_of(exc.value) == "owner_person_id"
    db = _db(True)
    asyncio.run(getattr(svc, create)(db, 1, payload))
    assert db.add.call_args_list[0][0][0].owner_person_id == 7


@pytest.mark.parametrize(
    "create,cls,ok,svc",
    [("create_truck", TruckCreate, TRUCK_OK, trucks_service), ("create_trailer", TrailerCreate, TRAILER_OK, trailers_service)],
    ids=IDS,
)
def test_rental_and_company_need_no_owner_person(create, cls, ok, svc) -> None:
    for kind in ("rental", "company", "leased"):
        db = _db(True)
        asyncio.run(getattr(svc, create)(db, 1, cls(**{**ok, "ownership_type": kind})))
        assert db.add.called


def test_edit_to_owner_operator_needs_owner_person() -> None:
    row = MagicMock(ownership_type="company", owner_person_id=None)
    db = _db(True)
    for svc, name, upd in ((trucks_service, "get_truck", TruckUpdate), (trailers_service, "get_trailer", TrailerUpdate)):
        orig = getattr(svc, name)
        setattr(svc, name, AsyncMock(return_value=row))
        try:
            fn = svc.update_truck if svc is trucks_service else svc.update_trailer
            with pytest.raises(HTTPException) as exc:
                asyncio.run(fn(db, 1, 5, upd(ownership_type="owner_operator")))
            assert _field_of(exc.value) == "owner_person_id"
        finally:
            setattr(svc, name, orig)


def test_edit_other_field_on_legacy_owner_operator_without_owner_not_rejected() -> None:
    row = MagicMock(ownership_type="owner_operator", owner_person_id=None)
    db = _db(True)
    orig = trucks_service.get_truck
    trucks_service.get_truck = AsyncMock(return_value=row)
    try:
        asyncio.run(trucks_service.update_truck(db, 1, 5, TruckUpdate(notes="hello")))
    finally:
        trucks_service.get_truck = orig
    assert row.notes == "hello"


# --- owner must be a driver ---


def test_owner_check_query_is_owner_operator_scoped() -> None:
    from sqlalchemy.dialects import postgresql

    from app.services.fleet_rules import owner_candidate_stmt

    sql = str(owner_candidate_stmt(1).compile(dialect=postgresql.dialect())).lower()
    assert "people.employment_relationship_type" in sql and "people.status" in sql
    assert "person_roles" not in sql  # no role condition (GR-6)


def test_non_owner_operator_rejected_with_field_error() -> None:
    payload = TruckCreate(**{**TRUCK_OK, "ownership_type": "owner_operator", "owner_person_id": 9})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(trucks_service.create_truck(_db(False), 1, payload))
    assert exc.value.status_code == 422
    assert _field_of(exc.value) == "owner_person_id"
    assert "active owner-operator" in exc.value.detail[0]["msg"]


def test_owner_candidates_route_registered_before_truck_id_and_bound() -> None:
    from app.routers.trucks import router

    paths = [r.path for r in router.routes if "GET" in getattr(r, "methods", set())]
    assert paths.index("/trucks/owner-candidates") < paths.index("/trucks/{truck_id}")
    from app.authz.routes import binding_for

    b = binding_for("GET", "/api/v1/trucks/owner-candidates")
    assert (b.resource, b.action) == ("assets.trucks", "view")
