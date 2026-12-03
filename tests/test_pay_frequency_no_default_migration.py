"""pf01_pay_frequency_no_default up/down. Throwaway group only: tools/run_tests.sh --throwaway."""
from __future__ import annotations

from sqlalchemy import create_engine, inspect

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401


def _column(url: str) -> dict:
    engine = create_engine(to_sync_pg_url(url))
    try:
        columns = inspect(engine).get_columns("compensation_profiles")
        return next(c for c in columns if c["name"] == "settlement_frequency")
    finally:
        engine.dispose()


def test_pf01_upgrade_downgrade_upgrade(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    run("upgrade", "head")
    assert _column(url)["default"] is None and _column(url)["nullable"] is False
    run("downgrade", "pr01_person_role_once")
    assert "BIWEEKLY" in _column(url)["default"] and _column(url)["nullable"] is False
    run("upgrade", "head")
    assert _column(url)["default"] is None
