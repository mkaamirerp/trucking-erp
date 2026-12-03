"""au01_one_audit_trail up/down. Throwaway group only: tools/run_tests.sh --throwaway (creates databases, downgrade)."""
from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import (  # noqa: F401  (scratch_db is a fixture)
    _alembic,
    _db_url,
    _tables,
    _version,
    pytestmark,
    scratch_db,
)

OLD_TABLES = {"audit_log", "tenant_audit_logs"}


def _shape(url: str):
    engine = create_engine(to_sync_pg_url(url))
    try:
        insp = inspect(engine)
        names = ["audit_events", *sorted(OLD_TABLES & set(insp.get_table_names()))]
        with engine.connect() as c:
            triggers = c.execute(
                text("select count(*) from pg_trigger where tgname = 'trg_audit_events_append_only'")
            ).scalar_one()
        return (
            {t: [(col["name"], str(col["type"]), col["nullable"], col["default"]) for col in insp.get_columns(t)] for t in names},
            {t: sorted(i["name"] for i in insp.get_indexes(t)) for t in names},
            triggers,
        )
    finally:
        engine.dispose()


def test_au01_upgrade_downgrade_upgrade(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    run("upgrade", "tenant_baseline")
    columns, indexes, triggers = _shape(url)
    assert OLD_TABLES <= _tables(url) and triggers == 0

    run("upgrade", "au01_one_audit_trail")
    upgraded = _shape(url)
    assert not (OLD_TABLES & _tables(url)) and upgraded[2] == 1
    assert "legacy_tenant_audit_log_id" not in [c[0] for c in upgraded[0]["audit_events"]]

    run("downgrade", "tenant_baseline")
    down_columns, down_indexes, down_triggers = _shape(url)
    assert down_triggers == 0 and down_indexes == indexes
    # The recreated column is appended last, so compare column sets.
    assert {t: sorted(c, key=str) for t, c in down_columns.items()} == {t: sorted(c, key=str) for t, c in columns.items()}

    run("upgrade", "head")
    assert _version(url) == "au01_one_audit_trail" and _shape(url)[2] == 1
