"""Fleet round 2 migration (fr02): lessor columns on trucks/trailers, asset_type on trucks; throwaway test tenant only."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

from tests.support.integration_isolation import (
    assert_integration_db_name_allowed,
    database_name_from_url,
    require_integration_tenant_database_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
BEFORE = "fr01_registration_owner_names"
AFTER = "fr02_fleet_lessor_asset_type"
LESSOR = {"lessor_name": 255, "lessor_address": 500, "lessor_phone": 50, "lessor_email": 255, "lessor_fax": 50}


def _url() -> str:
    raw = require_integration_tenant_database_url(context="test_fleet_round2_schema")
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
    assert_integration_db_name_allowed(database_name_from_url(_url()), context="test_fleet_round2_schema")
    _alembic("upgrade", "head")
    yield
    _alembic("upgrade", "head")


@pytest.mark.parametrize("table", ["trucks", "trailers"])
def test_lessor_columns_are_optional_text_of_the_agreed_lengths(table) -> None:
    cols = _columns(table)
    for name, length in LESSOR.items():
        assert cols[name]["nullable"] is True and cols[name]["type"].length == length


def test_asset_type_only_on_trucks() -> None:
    col = _columns("trucks")["asset_type"]
    assert col["nullable"] is True and col["type"].length == 100
    assert "asset_type" not in _columns("trailers")


def test_downgrade_removes_only_these_columns_and_upgrade_restores_them() -> None:
    _alembic("downgrade", BEFORE)
    for table in ("trucks", "trailers"):
        cols = _columns(table)
        assert not (set(LESSOR) | {"asset_type"}) & set(cols)
        assert {"registered_owner_name", "plate_owner_name"} <= set(cols)  # fr01 columns untouched
    _alembic("upgrade", "head")
    assert set(LESSOR) | {"asset_type"} <= set(_columns("trucks"))
    assert set(LESSOR) <= set(_columns("trailers"))


def test_revision_chain_and_no_constraints_or_tables() -> None:
    src = (REPO_ROOT / "alembic_tenant/versions/fr02_fleet_lessor_asset_type.py").read_text()
    assert f'down_revision = "{BEFORE}"' in src and f'revision = "{AFTER}"' in src
    for banned in ("create_table", "drop_table", "create_index", "create_unique", "create_foreign", "nullable=False", "server_default"):
        assert banned not in src
