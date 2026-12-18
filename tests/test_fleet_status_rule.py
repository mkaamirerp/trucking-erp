"""Fleet status rework (fr03) and the never-reuse unit-number rule; fabricated data on the throwaway test tenant DB."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, text

from app.models.fleet_enums import TrailerStatus, TruckStatus
from app.schemas.trailer import TRAILER_STATUSES, TrailerCreate, TrailerUpdate
from app.schemas.truck import TRUCK_STATUSES, TruckCreate, TruckUpdate
from app.services import trailers as trailers_service, trucks as trucks_service
from tests.support.integration_isolation import require_integration_tenant_database_url
from tests.test_fleet_round2_api import T1, T2, TRAILER_OK, TRUCK_OK, add_trailer, add_truck, with_db

REPO_ROOT = Path(__file__).resolve().parents[1]
FOUR = {"active", "out_of_service", "in_shop", "retired", "sold"}  # five since 2026-12-18; name kept
BEFORE, AFTER = "fr02_fleet_lessor_asset_type", "fr03_fleet_status_out_of_service"
TRUCK_NEW = {**TRUCK_OK, "ownership_type": "company"}
TRAILER_NEW = {**TRAILER_OK, "ownership_type": "company"}
CASES = [(TruckCreate, TruckUpdate, TRUCK_NEW), (TrailerCreate, TrailerUpdate, TRAILER_NEW)]
IDS = ["truck", "trailer"]


# --- the four statuses ---

def test_enums_and_validation_sets_are_the_same_four_for_trucks_and_trailers() -> None:
    assert TRUCK_STATUSES == TRAILER_STATUSES == FOUR
    assert {s.value for s in TruckStatus} == {s.value for s in TrailerStatus} == FOUR


@pytest.mark.parametrize("create,update,ok", CASES, ids=IDS)
@pytest.mark.parametrize("status", sorted(FOUR))
def test_each_of_the_four_statuses_is_accepted(create, update, ok, status) -> None:
    assert create(**{**ok, "status": status}).status == status
    assert update(status=status.upper()).status == status


@pytest.mark.parametrize("create,update,ok", CASES, ids=IDS)
def test_default_status_is_active(create, update, ok) -> None:
    assert create(**ok).status == "active"


@pytest.mark.parametrize("create,update,ok", CASES, ids=IDS)
def test_inactive_is_rejected_with_a_message_that_names_the_replacement(create, update, ok) -> None:
    for build in (lambda: create(**{**ok, "status": "inactive"}), lambda: update(status="inactive")):
        with pytest.raises(ValidationError) as exc:
            build()
        assert "replaced by 'out_of_service'" in str(exc.value)


@pytest.mark.parametrize("create,update,ok", CASES, ids=IDS)
def test_unknown_status_message_lists_the_four(create, update, ok) -> None:
    with pytest.raises(ValidationError) as exc:
        create(**{**ok, "status": "parked"})
    assert "active, in_shop, out_of_service, retired" in str(exc.value)


# --- migration fr03 ---

def _url() -> str:
    raw = require_integration_tenant_database_url(context="test_fleet_status_rule")
    return "postgresql://" + raw.split("postgresql+asyncpg://", 1)[1] if raw.startswith("postgresql+asyncpg://") else raw


def _alembic(*args: str) -> None:
    env = os.environ.copy()
    env["ALEMBIC_TENANT_DATABASE_URL"] = _url().replace("postgresql://", "postgresql+asyncpg://", 1)
    proc = subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic_tenant.ini", *args],
                          cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, f"alembic {args} failed:\n{proc.stdout}\n{proc.stderr}"


def _delete_tenant_rows(engine, tenant: int) -> None:
    with engine.begin() as c:
        for history in ("truck_unit_number_history", "trailer_unit_number_history"):
            if c.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{history}"}).scalar() is not None:
                c.execute(text(f"DELETE FROM {history} WHERE tenant_id=:t"), {"t": tenant})
        c.execute(text("DELETE FROM trucks WHERE tenant_id=:t"), {"t": tenant})
        c.execute(text("DELETE FROM trailers WHERE tenant_id=:t"), {"t": tenant})


def test_migration_maps_inactive_to_out_of_service_and_back_without_touching_other_rows() -> None:
    tenant = 9_900_003
    engine = create_engine(_url(), future=True)
    statuses = ["active", "in_shop", "retired", "out_of_service", "inactive"]
    try:
        _delete_tenant_rows(engine, tenant)
        _alembic("downgrade", BEFORE)
        with engine.begin() as c:
            for table in ("trucks", "trailers"):
                for i, s in enumerate(statuses):
                    c.execute(text(f"INSERT INTO {table} (tenant_id, unit_number, vin, status) VALUES (:t, :u, :v, :s)"),
                              {"t": tenant, "u": f"M{i}", "v": f"MIGVIN{table}{i}", "s": s})
        _alembic("upgrade", AFTER)

        def snapshot():
            with engine.connect() as c:
                return {table: dict(c.execute(text(f"SELECT unit_number, status FROM {table} WHERE tenant_id=:t"), {"t": tenant}).all())
                        for table in ("trucks", "trailers")}

        up = snapshot()
        for table in ("trucks", "trailers"):
            assert up[table] == {"M0": "active", "M1": "in_shop", "M2": "retired", "M3": "out_of_service", "M4": "out_of_service"}
        _alembic("downgrade", BEFORE)
        down = snapshot()
        for table in ("trucks", "trailers"):
            assert down[table] == {"M0": "active", "M1": "in_shop", "M2": "retired", "M3": "inactive", "M4": "inactive"}
    finally:
        _delete_tenant_rows(engine, tenant)
        _alembic("upgrade", "head")
        engine.dispose()


def test_migration_is_data_only() -> None:
    src = (REPO_ROOT / "alembic_tenant/versions/fr03_fleet_status_out_of_service.py").read_text()
    assert f'down_revision = "{BEFORE}"' in src and f'revision = "{AFTER}"' in src
    for banned in ("add_column", "drop_column", "create_table", "drop_table", "create_check", "create_unique", "alter_column"):
        assert banned not in src


# --- unit numbers are never reused ---

def _detail(exc: HTTPException) -> tuple[str, str]:
    item = exc.detail[0]
    return item["loc"][-1], item["msg"]


KINDS = [
    ("truck", TruckCreate, TruckUpdate, TRUCK_NEW, trucks_service.create_truck, trucks_service.update_truck, add_truck, trucks_service.list_trucks),
    ("trailer", TrailerCreate, TrailerUpdate, TRAILER_NEW, trailers_service.create_trailer, trailers_service.update_trailer, add_trailer, trailers_service.list_trailers),
]


@pytest.mark.parametrize("noun,Create,Update,ok,create,update,add,lst", KINDS, ids=IDS)
@with_db
async def test_creating_a_taken_number_is_a_clear_field_error_in_use_then_retired(db, noun, Create, Update, ok, create, update, add, lst) -> None:
    first = await create(db, T1, Create(**{**ok, "unit_number": "101"}))
    with pytest.raises(HTTPException) as exc:
        await create(db, T1, Create(**{**ok, "unit_number": "101", "vin": "1HGBH41JXMN109999"}))
    assert exc.value.status_code == 422
    assert _detail(exc.value) == ("unit_number", "Unit number 101 is already in use.")
    assert "retired" not in _detail(exc.value)[1]

    await update(db, T1, first.id, Update(status="retired"))
    with pytest.raises(HTTPException) as exc:
        await create(db, T1, Create(**{**ok, "unit_number": "101", "vin": "1HGBH41JXMN109999"}))
    assert _detail(exc.value) == ("unit_number", f"Unit number 101 is already used by a retired {noun} and cannot be reused.")

    await create(db, T1, Create(**{**ok, "unit_number": "102", "vin": "1HGBH41JXMN109998"}))  # a free number still works
    await create(db, T2, Create(**{**ok, "unit_number": "101"}))  # other companies have their own numbers


@pytest.mark.parametrize("noun,Create,Update,ok,create,update,add,lst", KINDS, ids=IDS)
@with_db
async def test_renaming_to_a_taken_number_is_refused_but_keeping_your_own_number_is_fine(db, noun, Create, Update, ok, create, update, add, lst) -> None:
    a = await create(db, T1, Create(**{**ok, "unit_number": "A1"}))
    b = await create(db, T1, Create(**{**ok, "unit_number": "B1", "vin": "1HGBH41JXMN109998"}))
    with pytest.raises(HTTPException) as exc:
        await update(db, T1, b.id, Update(unit_number="A1"))
    assert _detail(exc.value) == ("unit_number", "Unit number A1 is already in use.")
    await update(db, T1, a.id, Update(status="retired"))
    with pytest.raises(HTTPException) as exc:
        await update(db, T1, b.id, Update(unit_number="A1"))
    assert _detail(exc.value) == ("unit_number", f"Unit number A1 is already used by a retired {noun} and cannot be reused.")
    again = await update(db, T1, a.id, Update(unit_number="A1", notes="same number, other edit"))
    assert again.unit_number == "A1" and again.status == "retired"
    assert (await update(db, T1, b.id, Update(unit_number="B2"))).unit_number == "B2"


@pytest.mark.parametrize("noun,Create,Update,ok,create,update,add,lst", KINDS, ids=IDS)
@with_db
async def test_retired_units_keep_their_number_and_stay_in_the_list(db, noun, Create, Update, ok, create, update, add, lst) -> None:
    row = await create(db, T1, Create(**{**ok, "unit_number": "R7"}))
    await update(db, T1, row.id, Update(status="retired"))
    await add(db, T1, "ACT1", status="active")
    everything = await lst(db, T1)
    assert {i.unit_number: i.status for i in everything["items"]} == {"R7": "retired", "ACT1": "active"}
    retired_only = await lst(db, T1, status_filter=["retired"])
    assert [i.unit_number for i in retired_only["items"]] == ["R7"]
    both = await lst(db, T1, status_filter=["active", "retired"])
    assert both["total"] == 2
    oos = await lst(db, T1, status_filter=["out_of_service"])
    assert oos["total"] == 0


@with_db
async def test_db_unique_constraints_exist_for_unit_numbers_and_vins(db) -> None:
    await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_NEW, "unit_number": "V1"}))
    with pytest.raises(HTTPException) as exc:
        await trucks_service.create_truck(db, T1, TruckCreate(**{**TRUCK_NEW, "unit_number": "V2"}))  # same VIN
    assert exc.value.status_code == 422 and exc.value.detail[0]["loc"][-1] == "vin"  # now a field error, like trailers
    rows = (await db.execute(text(
        "SELECT conrelid::regclass::text, conname FROM pg_constraint "
        "WHERE contype='u' AND conname IN ('uq_trucks_tenant_unit_number','uq_trailers_tenant_unit_number','uq_trucks_tenant_vin')"))).all()
    assert {r[1] for r in rows} == {"uq_trucks_tenant_unit_number", "uq_trailers_tenant_unit_number", "uq_trucks_tenant_vin"}
