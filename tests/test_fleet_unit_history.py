"""Fleet fr04: capitals, unit-number history, "a number is never used twice", trailer VIN. Fabricated data, throwaway DB."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, select, text

from app.models.trailer_history import TrailerUnitNumberHistory
from app.models.truck_history import TruckUnitNumberHistory
from app.schemas.trailer import TrailerCreate, TrailerUpdate
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services import trailers as trailers_service, trucks as trucks_service
from app.services.fuel_historical_resolution import (
    HISTORY_KIND_UNIT,
    STATUS_RESOLVED,
    assert_history_rows_have_no_overlap,
    resolve_truck_from_unit_history,
)
from tests.support.integration_isolation import require_integration_tenant_database_url
from tests.test_fleet_round2_api import T1, T2, TRAILER_OK, TRUCK_OK, with_db
from tests.test_fleet_status_rule import _delete_tenant_rows

REPO_ROOT = Path(__file__).resolve().parents[1]
BEFORE, AFTER = "fr03_fleet_status_out_of_service", "fr04_fleet_unit_history_normalize"
TRUCK = {**TRUCK_OK, "ownership_type": "company"}
TRAILER = {**TRAILER_OK, "ownership_type": "company"}
VIN_A, VIN_B, VIN_C = "1HGBH41JXMN109186", "1HGBH41JXMN109187", "1HGBH41JXMN109188"


class Kind:
    def __init__(self, noun, Create, Update, base, create, update, history, fk, svc_list):
        self.noun, self.Create, self.Update, self.base = noun, Create, Update, base
        self.create, self.update, self.history, self.fk, self.list = create, update, history, fk, svc_list

    async def make(self, db, unit, vin):
        return await self.create(db, T1, self.Create(**{**self.base, "unit_number": unit, "vin": vin}))

    async def history_rows(self, db, unit_id=None):
        stmt = select(self.history).where(self.history.tenant_id == T1)
        if unit_id is not None:
            stmt = stmt.where(getattr(self.history, self.fk) == unit_id)
        rows = (await db.execute(stmt.order_by(self.history.effective_from, self.history.id))).scalars().all()
        return rows


TRUCKS = Kind("truck", TruckCreate, TruckUpdate, TRUCK, trucks_service.create_truck, trucks_service.update_truck, TruckUnitNumberHistory, "truck_id", trucks_service.list_trucks)
TRAILERS = Kind("trailer", TrailerCreate, TrailerUpdate, TRAILER, trailers_service.create_trailer, trailers_service.update_trailer, TrailerUnitNumberHistory, "trailer_id", trailers_service.list_trailers)
BOTH = [TRUCKS, TRAILERS]
IDS = ["truck", "trailer"]


def _err(exc: HTTPException) -> tuple[str, str]:
    item = exc.detail[0]
    return item["loc"][-1], item["msg"]


# --- A. capitals ---

@pytest.mark.parametrize("k", BOTH, ids=IDS)
def test_the_four_identifier_fields_become_trimmed_capitals_on_create_and_update(k) -> None:
    c = k.Create(**{**k.base, "unit_number": " t01 ", "vin": " 1hgbh41jxmn109186 ", "plate_number": " ab 12 ", "plate_region": " on "})
    assert (c.unit_number, c.vin, c.plate_number, c.plate_region) == ("T01", "1HGBH41JXMN109186", "AB 12", "ON")
    u = k.Update(unit_number=" t9 ", vin=" abc ", plate_number=" xy1 ", plate_region=" qc ")
    assert (u.unit_number, u.vin, u.plate_number, u.plate_region) == ("T9", "ABC", "XY1", "QC")


def test_free_text_is_left_alone() -> None:
    c = TruckCreate(**{**TRUCK, "make": "Kenworth", "notes": "keep Mixed Case", "registered_owner_name": "Example One Inc.",
                       "lessor_address": "1 Example St, Toronto"})
    assert (c.make, c.notes, c.registered_owner_name, c.lessor_address) == ("Kenworth", "keep Mixed Case", "Example One Inc.", "1 Example St, Toronto")


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_saved_rows_are_in_capitals(db, k) -> None:
    row = await k.create(db, T1, k.Create(**{**k.base, "unit_number": "t01", "vin": "1hgbh41jxmn109186", "plate_number": "ab 12", "plate_region": "on"}))
    assert (row.unit_number, row.vin, row.plate_number, row.plate_region) == ("T01", "1HGBH41JXMN109186", "AB 12", "ON")
    upd = await k.update(db, T1, row.id, k.Update(plate_number="zz 9", unit_number="t01"))
    assert (upd.plate_number, upd.unit_number) == ("ZZ 9", "T01")


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_numbers_compare_on_the_capitals_value(db, k) -> None:
    await k.make(db, "T01", VIN_A)
    with pytest.raises(HTTPException) as exc:
        await k.create(db, T1, k.Create(**{**k.base, "unit_number": "t01", "vin": VIN_B}))
    assert _err(exc.value) == ("unit_number", "Unit number T01 is already in use.")


# --- B. history ---

@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_history_row_on_create_and_on_every_rename(db, k) -> None:
    unit = await k.make(db, "A1", VIN_A)
    (first,) = await k.history_rows(db, unit.id)
    assert (first.unit_number, first.effective_to, first.reason) == ("A1", None, "created")
    await k.update(db, T1, unit.id, k.Update(unit_number="a2"))
    await k.update(db, T1, unit.id, k.Update(notes="not a rename") if k is TRUCKS else k.Update(plate_number="N1"))
    rows = await k.history_rows(db, unit.id)
    assert [(r.unit_number, r.effective_to is None) for r in rows] == [("A1", False), ("A2", True)]
    assert rows[1].reason == "renamed from A1" and rows[0].effective_to == rows[1].effective_from
    await k.update(db, T1, unit.id, k.Update(unit_number="A3"))
    assert [r.unit_number for r in await k.history_rows(db, unit.id)] == ["A1", "A2", "A3"]


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_changing_only_the_capitalisation_is_not_a_rename(db, k) -> None:
    unit = await k.make(db, "A1", VIN_A)
    await k.update(db, T1, unit.id, k.Update(unit_number="a1"))
    assert len(await k.history_rows(db, unit.id)) == 1


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_a_failed_create_leaves_no_history_row(db, k) -> None:
    await k.make(db, "A1", VIN_A)
    with pytest.raises(HTTPException):
        await k.make(db, "A1", VIN_B)
    assert len(await k.history_rows(db)) == 1


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_a_former_number_cannot_be_used_by_another_unit(db, k) -> None:
    one = await k.make(db, "101", VIN_A)
    other = await k.make(db, "202", VIN_B)
    await k.update(db, T1, one.id, k.Update(unit_number="103"))
    message = f"Unit number 101 was already used by another {k.noun} and cannot be used again."
    with pytest.raises(HTTPException) as exc:
        await k.make(db, "101", VIN_C)
    assert exc.value.status_code == 422 and _err(exc.value) == ("unit_number", message)
    with pytest.raises(HTTPException) as exc:
        await k.update(db, T1, other.id, k.Update(unit_number="101"))
    assert _err(exc.value) == ("unit_number", message)
    await k.make(db, "104", VIN_C)  # a number nobody used is free
    await k.create(db, T2, k.Create(**{**k.base, "unit_number": "101", "vin": VIN_A}))  # another company is separate


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_a_unit_may_go_back_to_its_own_former_number_and_history_stays_clean(db, k) -> None:
    unit = await k.make(db, "A1", VIN_A)
    await k.update(db, T1, unit.id, k.Update(unit_number="B1"))
    back = await k.update(db, T1, unit.id, k.Update(unit_number="A1"))
    assert back.unit_number == "A1"
    rows = await k.history_rows(db, unit.id)
    assert [(r.unit_number, r.effective_to is None) for r in rows] == [("A1", False), ("B1", False), ("A1", True)]
    as_dicts = [{"unit_number": r.unit_number, "truck_id": getattr(r, k.fk), "effective_from": r.effective_from, "effective_to": r.effective_to} for r in rows]
    assert_history_rows_have_no_overlap(as_dicts, kind=HISTORY_KIND_UNIT)  # Fuel's own overlap rule holds


@pytest.mark.parametrize("k", BOTH, ids=IDS)
@with_db
async def test_a_retired_units_number_stays_blocked_with_the_retired_wording(db, k) -> None:
    unit = await k.make(db, "R1", VIN_A)
    unit.status = "retired"  # the edit path no longer changes status (it needs a reason)
    await db.commit()
    with pytest.raises(HTTPException) as exc:
        await k.make(db, "R1", VIN_B)
    assert _err(exc.value) == ("unit_number", f"Unit number R1 is already used by a retired {k.noun} and cannot be reused.")


@with_db
async def test_fuel_can_read_the_history_the_service_writes(db) -> None:
    unit = await TRUCKS.make(db, "A1", VIN_A)
    await trucks_service.update_truck(db, T1, unit.id, TruckUpdate(unit_number="B1"))
    rows = [{"id": r.id, "truck_id": r.truck_id, "unit_number": r.unit_number, "effective_from": r.effective_from, "effective_to": r.effective_to}
            for r in await TRUCKS.history_rows(db, unit.id)]
    assert_history_rows_have_no_overlap(rows, kind=HISTORY_KIND_UNIT)
    old, new = rows
    before = resolve_truck_from_unit_history(unit_number_snapshot="A1", at=old["effective_from"], history_rows=rows)
    after = resolve_truck_from_unit_history(unit_number_snapshot="B1", at=new["effective_from"], history_rows=rows)
    assert before.status == after.status == STATUS_RESOLVED
    assert before.matched_ids == after.matched_ids == (unit.id,)


# --- C. trailer VIN ---

@with_db
async def test_trailer_vin_is_unique_per_company_with_a_field_error(db) -> None:
    await TRAILERS.make(db, "T1", VIN_A)
    with pytest.raises(HTTPException) as exc:
        await trailers_service.create_trailer(db, T1, TrailerCreate(**{**TRAILER, "unit_number": "T2", "vin": VIN_A.lower()}))
    assert exc.value.status_code == 422 and _err(exc.value) == ("vin", "VIN is already in the database")
    assert len(await TRAILERS.history_rows(db)) == 1  # nothing written for the refused one
    other = await TRAILERS.make(db, "T3", VIN_B)
    with pytest.raises(HTTPException) as exc:
        await trailers_service.update_trailer(db, T1, other.id, TrailerUpdate(vin=VIN_A))
    assert _err(exc.value) == ("vin", "VIN is already in the database")
    same = await trailers_service.update_trailer(db, T1, other.id, TrailerUpdate(vin=VIN_B.lower(), plate_number="x1"))
    assert same.vin == VIN_B  # keeping your own VIN is fine
    await trailers_service.create_trailer(db, T2, TrailerCreate(**{**TRAILER, "unit_number": "T1", "vin": VIN_A}))  # other company


# --- D. migration ---

def _url() -> str:
    raw = require_integration_tenant_database_url(context="test_fleet_unit_history")
    return "postgresql://" + raw.split("postgresql+asyncpg://", 1)[1] if raw.startswith("postgresql+asyncpg://") else raw


def _alembic_run(*args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["ALEMBIC_TENANT_DATABASE_URL"] = _url().replace("postgresql://", "postgresql+asyncpg://", 1)
    return subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic_tenant.ini", *args], cwd=REPO_ROOT, env=env, capture_output=True, text=True)


def _alembic(*args: str) -> None:
    proc = _alembic_run(*args)
    assert proc.returncode == 0, f"alembic {args} failed:\n{proc.stdout}\n{proc.stderr}"


MIG_TENANT = 9_900_004


@pytest.fixture()
def at_fr03():
    engine = create_engine(_url(), future=True)
    _delete_tenant_rows(engine, MIG_TENANT)
    _alembic("downgrade", BEFORE)
    try:
        yield engine
    finally:
        _delete_tenant_rows(engine, MIG_TENANT)
        _alembic("upgrade", "head")
        engine.dispose()


def _insert(engine, table, unit, vin, status="active", plate="ab1", region="on"):
    with engine.begin() as c:
        c.execute(text(f"INSERT INTO {table} (tenant_id, unit_number, vin, status, plate_number, plate_region) VALUES (:t,:u,:v,:s,:p,:r)"),
                  {"t": MIG_TENANT, "u": unit, "v": vin, "s": status, "p": plate, "r": region})


def test_migration_uppercases_both_tables_and_backfills_both_histories_including_retired(at_fr03) -> None:
    engine = at_fr03
    _insert(engine, "trucks", "t01", "mixedvin1")
    _insert(engine, "trucks", "t02", "mixedvin2", status="retired")
    _insert(engine, "trailers", "r01", "mixedvin3", status="retired")
    _insert(engine, "trailers", "r02", "mixedvin4")
    _alembic("upgrade", AFTER)
    with engine.connect() as c:
        for table in ("trucks", "trailers"):
            rows = c.execute(text(f"SELECT unit_number, vin, plate_number, plate_region FROM {table} WHERE tenant_id=:t ORDER BY id"), {"t": MIG_TENANT}).all()
            assert all(r.unit_number == r.unit_number.upper() and r.vin == r.vin.upper() and (r.plate_number, r.plate_region) == ("AB1", "ON") for r in rows)
        trucks = c.execute(text("SELECT unit_number, effective_to, reason FROM truck_unit_number_history WHERE tenant_id=:t ORDER BY unit_number"), {"t": MIG_TENANT}).all()
        trailers = c.execute(text("SELECT unit_number, effective_to FROM trailer_unit_number_history WHERE tenant_id=:t ORDER BY unit_number"), {"t": MIG_TENANT}).all()
    assert [(r.unit_number, r.effective_to) for r in trucks] == [("T01", None), ("T02", None)]  # retired T02 included
    assert [(r.unit_number, r.effective_to) for r in trailers] == [("R01", None), ("R02", None)]
    assert all(r.reason.startswith("backfill") for r in trucks)


def test_migration_stops_on_a_unit_number_collision_and_changes_nothing(at_fr03) -> None:
    engine = at_fr03
    _insert(engine, "trucks", "t01", "vinone1")
    _insert(engine, "trucks", "T01", "vintwo2")
    proc = _alembic_run("upgrade", AFTER)
    assert proc.returncode != 0 and "fr04 STOP" in proc.stderr + proc.stdout and "trucks.unit_number" in proc.stderr + proc.stdout
    with engine.connect() as c:
        assert sorted(r[0] for r in c.execute(text("SELECT unit_number FROM trucks WHERE tenant_id=:t"), {"t": MIG_TENANT})) == ["T01", "t01"]
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == BEFORE
        assert c.execute(text("SELECT to_regclass('public.trailer_unit_number_history')")).scalar() is None


@pytest.mark.parametrize("table,column", [("trailers", "vin"), ("trucks", "vin"), ("trailers", "unit_number")])
def test_migration_stops_when_vins_or_trailer_numbers_collide_after_capitals(at_fr03, table, column) -> None:
    engine = at_fr03
    first = ("u1", "vinx1") if column == "vin" else ("t1", "va")
    if column == "vin":
        _insert(engine, table, "u1", "abcvin")
        _insert(engine, table, "u2", "ABCVIN")
    else:
        _insert(engine, table, "tr1", "va1")
        _insert(engine, table, "TR1", "va2")
    proc = _alembic_run("upgrade", AFTER)
    assert proc.returncode != 0 and f"{table}.{column}" in proc.stderr + proc.stdout
    with engine.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == BEFORE


def test_migration_creates_the_trailer_history_table_like_the_truck_one_and_downgrades_cleanly(at_fr03) -> None:
    engine = at_fr03
    _insert(engine, "trucks", "t01", "vinone1")
    _alembic("upgrade", AFTER)
    insp = inspect(engine)
    assert {c["name"] for c in insp.get_columns("trailer_unit_number_history")} == {c["name"] for c in insp.get_columns("truck_unit_number_history")} - {"truck_id"} | {"trailer_id"}
    assert {i["name"] for i in insp.get_indexes("trailer_unit_number_history") if i["name"].startswith("ix_")} == {
        "ix_trailer_unit_number_history_tenant_id", "ix_trailer_unit_number_history_tenant_trailer", "ix_trailer_unit_number_history_tenant_unit_from"}
    fk = insp.get_foreign_keys("trailer_unit_number_history")[0]
    assert fk["constrained_columns"] == ["tenant_id", "trailer_id"] and fk["referred_table"] == "trailers"
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM truck_unit_number_history WHERE tenant_id=:t"), {"t": MIG_TENANT}).scalar() == 1
    _alembic("downgrade", BEFORE)
    assert "trailer_unit_number_history" not in inspect(engine).get_table_names()
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM truck_unit_number_history WHERE tenant_id=:t"), {"t": MIG_TENANT}).scalar() == 0  # backfilled rows removed


def test_migration_leaves_existing_history_rows_and_the_trailer_vin_index_alone(at_fr03) -> None:
    engine = at_fr03
    _insert(engine, "trucks", "x1", "vinone1")
    with engine.begin() as c:
        tid = c.execute(text("SELECT id FROM trucks WHERE tenant_id=:t"), {"t": MIG_TENANT}).scalar()
        c.execute(text("INSERT INTO truck_unit_number_history (tenant_id, truck_id, unit_number, effective_from) VALUES (:t, :i, 'x1', now())"), {"t": MIG_TENANT, "i": tid})
    _alembic("upgrade", AFTER)
    with engine.connect() as c:
        rows = c.execute(text("SELECT unit_number, reason FROM truck_unit_number_history WHERE tenant_id=:t"), {"t": MIG_TENANT}).all()
        idx = c.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname='uq_trailers_tenant_vin'")).scalar()
    assert [(r.unit_number, r.reason) for r in rows] == [("x1", None)]  # lower-case Fuel row untouched, no duplicate backfill
    assert "UNIQUE" in idx and "(tenant_id, vin)" in idx
