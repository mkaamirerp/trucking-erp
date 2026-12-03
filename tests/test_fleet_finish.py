"""Fleet finish-up: truck VIN field error, truck starting-ownership history, saved registration file. Fabricated data."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.authz.routes import binding_for
from app.models.truck_history import TruckOwnershipHistory
from app.schemas.trailer import TrailerCreate
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services import fleet_registration_document as docs
from app.services import trailers as trailers_service, trucks as trucks_service
from tests.test_fleet_round2_api import T1, T2, TRAILER_OK, TRUCK_OK, with_db

VIN_A, VIN_B = "1HGBH41JXMN109186", "1HGBH41JXMN109187"


def _err(exc: HTTPException) -> tuple[str, str]:
    item = exc.detail[0]
    return item["loc"][-1], item["msg"]


# --- 1. duplicate truck VIN ---

@with_db
async def test_duplicate_truck_vin_is_a_field_error_on_create_and_edit(db) -> None:
    await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "A1", "vin": VIN_A}))
    with pytest.raises(HTTPException) as exc:
        await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "A2", "vin": VIN_A.lower()}))
    assert exc.value.status_code == 422 and _err(exc.value) == ("vin", "VIN is already in the database")
    other = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "A3", "vin": VIN_B}))
    with pytest.raises(HTTPException) as exc:
        await trucks_service.update_truck(db, T1, other.id, TruckUpdate(vin=VIN_A))
    assert _err(exc.value) == ("vin", "VIN is already in the database")
    assert (await trucks_service.update_truck(db, T1, other.id, TruckUpdate(vin=VIN_B.lower(), notes="same VIN"))).vin == VIN_B
    await trucks_service.create_truck(db, T2, TruckCreate(**{**TRUCK_OK, "unit_number": "A1", "vin": VIN_A}))  # another company


@with_db
async def test_a_refused_truck_leaves_no_history_rows(db) -> None:
    await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "A1", "vin": VIN_A}))
    with pytest.raises(HTTPException):
        await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "A2", "vin": VIN_A}))
    assert len((await db.execute(select(TruckOwnershipHistory).where(TruckOwnershipHistory.tenant_id == T1))).scalars().all()) == 1


@pytest.mark.parametrize("vin", ["SHORT1", "IOQ12345678901234", "1HGBH41JXMN10918X"])
@with_db
async def test_a_badly_formed_vin_is_not_refused_on_trucks_or_trailers(db, vin) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "B1", "vin": vin}))
    trailer = await trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER_OK, "unit_number": "B2", "vin": vin}))
    assert truck.vin == trailer.vin == vin.upper()


# --- 3. starting ownership history ---

async def _ownership_rows(db, truck_id):
    return (await db.execute(select(TruckOwnershipHistory).where(TruckOwnershipHistory.tenant_id == T1, TruckOwnershipHistory.truck_id == truck_id))).scalars().all()


@pytest.mark.parametrize("ownership", ["company", "rental", "leased"])
@with_db
async def test_truck_create_writes_one_starting_ownership_row(db, ownership) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "O1", "ownership_type": ownership}))
    (row,) = await _ownership_rows(db, truck.id)
    assert (row.ownership_type, row.effective_to, row.reason, row.owner_person_id) == (ownership, None, "created", None)
    assert row.effective_from is not None


@with_db
async def test_an_ownership_change_closes_the_row_and_opens_a_new_one(db) -> None:
    truck = await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "O2", "ownership_type": "rental"}))
    await trucks_service.update_truck(db, T1, truck.id, TruckUpdate(notes="edit", unit_number="O3"))
    assert len(await _ownership_rows(db, truck.id)) == 1  # not an ownership change
    await trucks_service.update_truck(db, T1, truck.id, TruckUpdate(ownership_type="company"))
    old, new = sorted(await _ownership_rows(db, truck.id), key=lambda r: r.id)
    assert (old.ownership_type, new.ownership_type, new.effective_to) == ("rental", "company", None)
    assert old.effective_to == new.effective_from


@with_db
async def test_trailers_get_no_ownership_history(db) -> None:
    await trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER_OK, "unit_number": "T9"}))
    assert (await db.execute(select(TruckOwnershipHistory).where(TruckOwnershipHistory.tenant_id == T1))).scalars().all() == []


# --- 4. saved registration file ---

class FakeStorage:
    def __init__(self):
        self.files: dict[str, bytes] = {}

    async def save_bytes(self, tenant_slug, module, kind, name, data, *, filename_hint=None, content_type=None):
        key = f"{tenant_slug}/{module}/{kind}/{name}"
        self.files[key] = data
        return type("Stored", (), {"storage_key": key})()

    def read_bytes(self, storage_key, module=None, tenant_slug=None):
        return self.files[storage_key]


PDF = b"%PDF-1.4\n" + b"0" * 40


@pytest.fixture()
def storage(monkeypatch):
    fake = FakeStorage()
    monkeypatch.setattr(docs, "get_storage", lambda: fake)
    monkeypatch.setattr(docs, "validate_upload", lambda data: "pdf" if data[:5] == b"%PDF-" else "jpg")
    return fake


@pytest.mark.parametrize("kind", ["truck", "trailer"])
@with_db
async def test_saved_registration_is_found_and_read_back_none_when_not_saved(db, storage, kind) -> None:
    unit = await (trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "D1"})) if kind == "truck" else
                  trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER_OK, "unit_number": "D1"})))
    assert await docs.latest_registration_document(db, T1, kind, unit.id) is None
    assert docs.registration_document_info(None) is None
    saved = await docs.save_registration_document(db, T1, "demo", kind, unit.id, PDF, "scan.pdf")
    found = await docs.latest_registration_document(db, T1, kind, unit.id)
    assert found.id == saved.id and docs.registration_document_info(found)["filename"] == "scan.pdf"
    data, content_type, name = docs.read_registration_file(found, "demo")
    assert (data, content_type, name) == (PDF, "application/pdf", "registration.pdf")
    assert await docs.latest_registration_document(db, T2, kind, unit.id) is None  # another company sees nothing
    newer = await docs.save_registration_document(db, T1, "demo", kind, unit.id, b"\xff\xd8\xff" + b"0" * 20, "second.jpg")
    assert (await docs.latest_registration_document(db, T1, kind, unit.id)).id == newer.id  # newest wins
    assert docs.read_registration_file(newer, "demo")[1] == "image/jpeg"


@pytest.mark.parametrize("kind", ["truck", "trailer"])
@with_db
async def test_registration_routes_return_info_file_and_404s(db, storage, kind) -> None:
    from app.routers import trailers as trailers_router, trucks as trucks_router

    router, info_fn, file_fn = (trucks_router, trucks_router.registration_document_info, trucks_router.registration_document_file) if kind == "truck" else (
        trailers_router, trailers_router.registration_document_info, trailers_router.registration_document_file)
    unit = await (trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_OK, "unit_number": "R1"})) if kind == "truck" else
                  trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER_OK, "unit_number": "R1"})))
    assert await info_fn(unit.id, tenant_id=T1, _user=None, db=db) is None
    with pytest.raises(HTTPException) as exc:
        await file_fn(unit.id, tenant_id=T1, tenant_slug="demo", _user=None, db=db)
    assert exc.value.status_code == 404
    await docs.save_registration_document(db, T1, "demo", kind, unit.id, PDF, "scan.pdf")
    assert (await info_fn(unit.id, tenant_id=T1, _user=None, db=db))["filename"] == "scan.pdf"
    resp = await file_fn(unit.id, tenant_id=T1, tenant_slug="demo", _user=None, db=db)
    assert resp.body == PDF and resp.media_type == "application/pdf" and "inline" in resp.headers["content-disposition"]
    for fn, args in ((info_fn, {}), (file_fn, {"tenant_slug": "demo"})):  # a unit of another company is "not found"
        with pytest.raises(HTTPException) as exc:
            await fn(unit.id, tenant_id=T2, _user=None, db=db, **args)
        assert exc.value.status_code == 404


@pytest.mark.parametrize("module", ["trucks", "trailers"])
def test_registration_view_routes_need_view_permission_of_that_module(module) -> None:
    id_name = "truck_id" if module == "trucks" else "trailer_id"
    for suffix in ("", "/file"):
        b = binding_for("GET", f"/api/v1/{module}/{{{id_name}}}/registration-document{suffix}")
        assert (b.resource, b.action) == (f"assets.{module}", "view")
    up = binding_for("POST", f"/api/v1/{module}/{{{id_name}}}/registration-document")
    assert up.action == "manage"  # saving stays a manage action
