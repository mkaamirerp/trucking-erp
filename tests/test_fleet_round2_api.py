"""Fleet round 2 on the throwaway test tenant DB: rental/lease fields, asset-type suggestions, list search, authz.

All data is fabricated and removed again; a high fake tenant id keeps it away from anything else in the test DB.
"""

from __future__ import annotations

import asyncio
import os

import pytest
from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.authz.routes import binding_for
from app.models.person import Person
from app.models.trailer import Trailer
from app.models.trailer_history import TrailerUnitNumberHistory
from app.models.truck import Truck
from app.models.truck_history import TruckOwnershipHistory, TruckUnitNumberHistory
from app.models.fleet_document import FleetDocument
from app.schemas.trailer import TrailerCreate, TrailerResponse, TrailerUpdate
from app.schemas.truck import TruckCreate, TruckResponse, TruckUpdate
from app.services import fleet_search, trailers as trailers_service, trucks as trucks_service
from tests.support.integration_isolation import require_integration_tenant_database_url

T1, T2 = 9_900_001, 9_900_002
TRUCK_OK = dict(ownership_type="rental", unit_number="R1", vin="1HGBH41JXMN109186", plate_number="ABC123",
                plate_region="ON", year=2020, make="Kenworth")
TRAILER_OK = {**TRUCK_OK, "unit_number": "RT1", "vin": "1HGBH41JXMN109187"}
LESSOR = dict(lessor_name="  Example Rentals Ltd ", lessor_address="1 Example St", lessor_phone="555-0100",
              lessor_email="rent@example.test", lessor_fax="555-0101")


def _async_url() -> str:
    raw = require_integration_tenant_database_url(context="test_fleet_round2_api")
    return raw if raw.startswith("postgresql+asyncpg://") else raw.replace("postgresql://", "postgresql+asyncpg://", 1)


def with_db(fn):
    import functools
    import inspect

    """Run an async test body against the throwaway DB, wiping this test's fake tenants before and after."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        async def go():
            engine = create_async_engine(_async_url())
            Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
            try:
                async with Session() as db:
                    await _wipe(db)
                    try:
                        await fn(db, *args, **kwargs)
                    finally:
                        await db.rollback()
                        await _wipe(db)
            finally:
                await engine.dispose()
        asyncio.run(go())
    params = list(inspect.signature(fn).parameters.values())[1:]  # pytest must not see the injected db argument
    wrapper.__signature__ = inspect.Signature(params)
    return wrapper


async def _wipe(db: AsyncSession) -> None:
    for model in (TruckUnitNumberHistory, TruckOwnershipHistory, TrailerUnitNumberHistory, FleetDocument, Truck, Trailer, Person):
        await db.execute(delete(model).where(model.tenant_id.in_([T1, T2])))
    await db.commit()


async def add_person(db, tenant, first, last) -> int:
    p = Person(tenant_id=tenant, first_name=first, last_name=last)
    db.add(p)
    await db.commit()
    return p.id


async def add_truck(db, tenant, unit, **kw):
    kw.setdefault("vin", f"VIN{tenant}{unit}")
    t = Truck(tenant_id=tenant, unit_number=unit, ownership_type=kw.pop("ownership_type", "company"), **kw)
    db.add(t)
    await db.commit()
    return t


async def add_trailer(db, tenant, unit, **kw):
    kw.setdefault("vin", f"TVIN{tenant}{unit}")
    t = Trailer(tenant_id=tenant, unit_number=unit, ownership_type=kw.pop("ownership_type", "company"), **kw)
    db.add(t)
    await db.commit()
    return t


# --- rental / lease fields ---

@pytest.mark.parametrize("cls,ok,resp", [(TruckCreate, TRUCK_OK, TruckResponse), (TrailerCreate, TRAILER_OK, TrailerResponse)], ids=["truck", "trailer"])
def test_lessor_fields_accepted_trimmed_and_optional(cls, ok, resp) -> None:
    assert cls(**ok).lessor_name is None  # optional: mandatory fields unchanged
    p = cls(**{**ok, **LESSOR, "lessor_fax": "   "})
    assert p.lessor_name == "Example Rentals Ltd" and p.lessor_email == "rent@example.test" and p.lessor_fax is None
    assert {"lessor_name", "lessor_address", "lessor_phone", "lessor_email", "lessor_fax"} <= set(resp.model_fields)


@pytest.mark.parametrize("cls,field,n", [(TruckCreate, "lessor_name", 256), (TruckCreate, "lessor_address", 501),
                                          (TruckCreate, "lessor_phone", 51), (TrailerCreate, "lessor_email", 256),
                                          (TrailerCreate, "lessor_fax", 51)])
def test_lessor_lengths_enforced(cls, field, n) -> None:
    ok = TRUCK_OK if cls is TruckCreate else TRAILER_OK
    with pytest.raises(ValidationError):
        cls(**{**ok, field: "x" * n})


@pytest.mark.parametrize("kind", ["truck", "trailer"])
@with_db
async def test_lessor_values_saved_returned_and_kept_when_ownership_changes_away(db, kind) -> None:
    svc, create, update, ok = (trucks_service.create_truck, TruckCreate, TruckUpdate, TRUCK_OK) if kind == "truck" else (
        trailers_service.create_trailer, TrailerCreate, TrailerUpdate, TRAILER_OK)
    get = trucks_service.get_truck if kind == "truck" else trailers_service.get_trailer
    upd = trucks_service.update_truck if kind == "truck" else trailers_service.update_trailer
    row = await svc(db, T1, create(**{**ok, **LESSOR}))
    assert row.lessor_name == "Example Rentals Ltd" and row.lessor_phone == "555-0100"
    await upd(db, T1, row.id, update(ownership_type="company"))
    after = await get(db, T1, row.id)
    assert after.ownership_type == "company" and after.lessor_name == "Example Rentals Ltd" and after.lessor_address == "1 Example St"
    await upd(db, T1, row.id, update(lessor_phone="555-0199"))
    assert (await get(db, T1, row.id)).lessor_phone == "555-0199"


# --- asset type ---

def test_asset_type_is_trucks_only_trimmed_and_free_text() -> None:
    assert TruckCreate(**{**TRUCK_OK, "asset_type": "  Pickup Truck  "}).asset_type == "Pickup Truck"
    assert TruckCreate(**{**TRUCK_OK, "asset_type": "   "}).asset_type is None
    assert TruckUpdate(asset_type=" Car ").asset_type == "Car"
    with pytest.raises(ValidationError):
        TruckCreate(**{**TRUCK_OK, "asset_type": "x" * 101})
    assert "asset_type" not in TrailerCreate.model_fields and "asset_type" in TruckResponse.model_fields


@with_db
async def test_suggestions_are_starters_plus_saved_values_merged_case_insensitive_without_duplicates(db) -> None:
    assert await trucks_service.asset_type_suggestions(db, T1) == ["Box Truck", "Day Cab", "Flatbed", "Pickup Truck", "Sleeper", "Straight Truck", "Tanker", "Van"]
    for i, t in enumerate(["day cab", "Pickup Truck", "pickup truck", "Car", None, "VAN"]):
        await add_truck(db, T1, f"U{i}", asset_type=t)
    await add_truck(db, T2, "OTHER", asset_type="Other Company Type")
    got = await trucks_service.asset_type_suggestions(db, T1)
    assert [g.lower() for g in got] == ["box truck", "car", "day cab", "flatbed", "pickup truck", "sleeper", "straight truck", "tanker", "van"]
    assert "Day Cab" in got and "Van" in got  # a starter keeps its own spelling when the owner typed it differently
    assert "Other Company Type" not in got  # per company
    assert "Other Company Type" in await trucks_service.asset_type_suggestions(db, T2)


def test_suggestions_route_is_before_truck_id_and_bound_to_trucks_view() -> None:
    from app.routers.trucks import router

    paths = [r.path for r in router.routes if "GET" in getattr(r, "methods", set())]
    assert paths.index("/trucks/asset-type-suggestions") < paths.index("/trucks/{truck_id}")
    b = binding_for("GET", "/api/v1/trucks/asset-type-suggestions")
    assert (b.resource, b.action) == ("assets.trucks", "view")


def test_suggestions_route_needs_login_and_the_permission_check(monkeypatch) -> None:
    from app.routers.trucks import asset_type_suggestions
    import inspect

    deps = {p.name: p.default.dependency.__name__ for p in inspect.signature(asset_type_suggestions).parameters.values()
            if hasattr(p.default, "dependency")}
    assert deps["_user"] == "get_current_user" and deps["tenant_id"] == "require_tenant"


# --- search ---

@pytest.mark.parametrize("col,term,unit", [
    ("unit_number", "u-77", "U-77"), ("vin", "zzvin999", "A2"), ("plate_number", "xq 42", "A3"),
    ("make", "peterbilt", "A4"), ("model", "t680", "A5"),
    ("registered_owner_name", "maple holdings", "A6"), ("plate_owner_name", "northern carriers", "A7"),
])
@with_db
async def test_search_matches_each_field_case_insensitively_on_trucks(db, col, term, unit) -> None:
    vals = {"unit_number": "U-77", "vin": "ZZVIN999", "plate_number": "XQ 42", "make": "Peterbilt", "model": "T680",
            "registered_owner_name": "Maple Holdings Inc", "plate_owner_name": "Northern Carriers Ltd"}
    await add_truck(db, T1, unit, **({col: vals[col]} if col != "unit_number" else {}))
    await add_truck(db, T1, "NOISE", vin="NOISEVIN")
    if col == "unit_number":
        await db.execute(Truck.__table__.update().where(Truck.tenant_id == T1, Truck.unit_number == unit).values(unit_number="U-77"))
        await db.commit()
    res = await trucks_service.list_trucks(db, T1, q=term)
    assert [t.unit_number for t in res["items"]] == [unit if col != "unit_number" else "U-77"] and res["total"] == 1
    assert (await trucks_service.list_trucks(db, T1, q=term.upper()))["total"] == 1


@with_db
async def test_search_matches_the_owner_drivers_name_on_trucks_and_trailers(db) -> None:
    pid = await add_person(db, T1, "Quentin", "Marlowe")
    await add_truck(db, T1, "OP1", ownership_type="owner_operator", owner_person_id=pid)
    await add_trailer(db, T1, "OPT1", ownership_type="owner_operator", owner_person_id=pid)
    await add_truck(db, T1, "OTHER")
    for q in ("marlowe", "QUENTIN", "quentin marlowe"):
        assert [t.unit_number for t in (await trucks_service.list_trucks(db, T1, q=q))["items"]] == ["OP1"]
        assert [t.unit_number for t in (await trailers_service.list_trailers(db, T1, q=q))["items"]] == ["OPT1"]


@with_db
async def test_search_on_trailers_uses_the_same_fields(db) -> None:
    await add_trailer(db, T1, "T-5", plate_number="TRL555", make="Great Dane", registered_owner_name="Birch Leasing")
    await add_trailer(db, T1, "T-6", model="Reefer X")
    for q, want in (("t-5", "T-5"), ("trl555", "T-5"), ("great", "T-5"), ("birch", "T-5"), ("reefer", "T-6")):
        assert [t.unit_number for t in (await trailers_service.list_trailers(db, T1, q=q))["items"]] == [want]


@with_db
async def test_empty_search_is_the_full_list_no_match_is_empty_and_other_tenants_are_invisible(db) -> None:
    await add_truck(db, T1, "A1")
    await add_truck(db, T1, "A2")
    await add_truck(db, T2, "A1-OTHER")
    assert (await trucks_service.list_trucks(db, T1))["total"] == 2
    for blank in ("", "   ", None):
        assert (await trucks_service.list_trucks(db, T1, q=blank))["total"] == 2
    none = await trucks_service.list_trucks(db, T1, q="nothing-like-this")
    assert none["items"] == [] and none["total"] == 0
    assert (await trucks_service.list_trucks(db, T1, q="other"))["total"] == 0


@with_db
async def test_search_treats_percent_and_underscore_literally_and_pages_the_matches(db) -> None:
    await add_truck(db, T1, "P1", plate_number="50%OFF")
    await add_truck(db, T1, "P2", plate_number="500FF")
    assert [t.unit_number for t in (await trucks_service.list_trucks(db, T1, q="50%"))["items"]] == ["P1"]
    assert (await trucks_service.list_trucks(db, T1, q="_"))["total"] == 0
    for i in range(5):
        await add_truck(db, T1, f"M{i}", make="Mackish")
    page = await trucks_service.list_trucks(db, T1, q="mack", page=2, size=2)
    assert page["total"] == 5 and len(page["items"]) == 2


def test_search_field_list_lives_in_one_place() -> None:
    assert set(fleet_search.SEARCH_COLUMNS) == {"unit_number", "vin", "plate_number", "make", "model", "registered_owner_name", "plate_owner_name"}


@pytest.mark.parametrize("path", ["/api/v1/trucks", "/api/v1/trailers"])
def test_list_routes_keep_their_view_permission_and_take_q(path) -> None:
    b = binding_for("GET", path)
    assert b.action == "view"
    from app.routers import trailers, trucks

    fn = trucks.list_trucks if path.endswith("trucks") else trailers.list_trailers
    import inspect

    assert "q" in inspect.signature(fn).parameters
