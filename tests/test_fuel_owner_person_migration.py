"""fo01_fuel_owner_person up/down. Throwaway group only: tools/run_tests.sh --throwaway."""
from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401

BEFORE = "rr01_no_default_role"


def test_fo01_upgrade_downgrade_upgrade_renames_stored_values(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    engine = create_engine(to_sync_pg_url(url))

    def state():
        inspector = inspect(engine)
        columns = {c["name"] for c in inspector.get_columns("truck_ownership_history")}
        check = next(c["sqltext"] for c in inspector.get_check_constraints("fuel_source_batches")
                     if c["name"] == "ck_fuel_source_batches_source_type")
        with engine.connect() as db:
            connection = db.execute(text("select connection_method from fuel_provider_connections")).scalar_one()
        return columns & {"owner_person_id", "owner_operator_payee_id"}, "MANUAL_ENTRY" in check, connection

    try:
        run("upgrade", BEFORE)
        with engine.begin() as db:
            db.execute(text(
                "insert into fuel_provider_connections (tenant_id, provider_code, connection_method) "
                "values (1, 'MANUAL', 'MANUAL_DRIVER')"))
        run("upgrade", "head")
        assert state() == ({"owner_person_id"}, True, "MANUAL_ENTRY")
        run("downgrade", BEFORE)
        assert state() == ({"owner_operator_payee_id"}, False, "MANUAL_DRIVER")
        run("upgrade", "head")
        assert state() == ({"owner_person_id"}, True, "MANUAL_ENTRY")
    finally:
        engine.dispose()
