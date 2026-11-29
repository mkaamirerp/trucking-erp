"""Fleet registration owner names: migration up/down on the throwaway test tenant DB (tenant_pytest only)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

from tests.support.integration_isolation import (
    assert_integration_db_name_allowed,
    database_name_from_url,
    require_integration_tenant_database_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
BEFORE = "cp01_company_profile"
AFTER = "fr01_registration_owner_names"
COLUMNS = ("registered_owner_name", "plate_owner_name")


def _url() -> str:
    raw = require_integration_tenant_database_url(context="test_fleet_registration_owner_names_schema")
    return "postgresql://" + raw.split("postgresql+asyncpg://", 1)[1] if raw.startswith("postgresql+asyncpg://") else raw


def _alembic(*args: str) -> None:
    env = os.environ.copy()
    env["ALEMBIC_TENANT_DATABASE_URL"] = _url().replace("postgresql://", "postgresql+asyncpg://", 1)
    proc = subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic_tenant.ini", *args],
                          cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, f"alembic {args} failed:\n{proc.stdout}\n{proc.stderr}"


def _columns(table: str) -> dict[str, dict]:
    engine = create_engine(_url(), future=True)
    try:
        with engine.connect() as conn:
            return {c["name"]: c for c in inspect(conn).get_columns(table)}
    finally:
        engine.dispose()


@pytest.fixture(scope="module", autouse=True)
def _at_new_head():
    assert_integration_db_name_allowed(database_name_from_url(_url()), context="test_fleet_registration_owner_names_schema")
    _alembic("upgrade", AFTER)
    yield
    _alembic("upgrade", "head")


@pytest.mark.parametrize("table", ["trucks", "trailers"])
def test_upgrade_adds_two_optional_255_text_columns(table) -> None:
    cols = _columns(table)
    for name in COLUMNS:
        assert name in cols and cols[name]["nullable"] is True
        assert cols[name]["type"].length == 255


def test_existing_rows_get_null_and_downgrade_then_upgrade_round_trips() -> None:
    engine = create_engine(_url(), future=True)
    try:
        with engine.connect() as conn:
            for table in ("trucks", "trailers"):
                filled = conn.execute(text(f"SELECT count(*) FROM {table} WHERE registered_owner_name IS NOT NULL OR plate_owner_name IS NOT NULL")).scalar_one()
                assert filled == 0
        _alembic("downgrade", BEFORE)
        for table in ("trucks", "trailers"):
            assert not set(COLUMNS) & set(_columns(table))
        _alembic("upgrade", "head")
        for table in ("trucks", "trailers"):
            assert set(COLUMNS) <= set(_columns(table))
    finally:
        engine.dispose()


def test_only_these_columns_are_in_the_revision() -> None:
    src = (REPO_ROOT / "alembic_tenant/versions/fr01_registration_owner_names.py").read_text()
    assert src.count("add_column") == 1 and src.count("drop_column") == 1  # loops over 2 tables x 2 columns
    assert "create_table" not in src and "drop_table" not in src
