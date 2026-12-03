"""pr01_person_role_once up/down. Throwaway group only: tools/run_tests.sh --throwaway (creates databases, downgrade)."""
from __future__ import annotations

from sqlalchemy import create_engine, inspect

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401


def _uniques(url: str) -> set[str]:
    engine = create_engine(to_sync_pg_url(url))
    try:
        return {u["name"] for u in inspect(engine).get_unique_constraints("person_roles")}
    finally:
        engine.dispose()


def _is_active_default(url: str) -> str:
    engine = create_engine(to_sync_pg_url(url))
    try:
        return next(c["default"] for c in inspect(engine).get_columns("person_roles") if c["name"] == "is_active")
    finally:
        engine.dispose()


def test_pr01_upgrade_downgrade_upgrade(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    run("upgrade", "head")
    assert "uq_person_roles_tenant_person_role" in _uniques(url) and _is_active_default(url) == "true"
    run("downgrade", "au01_one_audit_trail")
    assert "uq_person_roles_tenant_person_role" not in _uniques(url) and _is_active_default(url) == "false"
    run("upgrade", "head")
    assert "uq_person_roles_tenant_person_role" in _uniques(url)
