"""au02_audit_no_truncate up/down and the refusal. Throwaway group only: tools/run_tests.sh --throwaway."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401


def test_au02_truncate_is_refused_upgrade_downgrade_upgrade(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    engine = create_engine(to_sync_pg_url(url))

    def truncate() -> None:
        with engine.begin() as db:
            db.execute(text("TRUNCATE public.audit_events"))

    try:
        run("upgrade", "head")
        with pytest.raises(DBAPIError, match="audit_events is append-only: TRUNCATE refused"):
            truncate()
        run("downgrade", "fo01_fuel_owner_person")
        truncate()  # without au02 it goes through
        run("upgrade", "head")
        with pytest.raises(DBAPIError, match="TRUNCATE refused"):
            truncate()
    finally:
        engine.dispose()
