"""cur01 up/down: ISO backfill, unmapped -> NULL + review, checks. Throwaway group only."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401


def test_cur01_backfill_checks_upgrade_downgrade_upgrade(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())

    def run(*args: str) -> None:
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]

    engine = create_engine(to_sync_pg_url(url))

    def sql(statement: str):
        with engine.begin() as db:
            result = db.execute(text(statement))
            return result.all() if result.returns_rows else None

    try:
        run("upgrade", "py01_scenario_pay")
        # Rows without their parent batch are enough to exercise the backfill (scratch database only).
        for (name,) in sql(
            "SELECT conname FROM pg_constraint WHERE conrelid = 'fuel_transactions'::regclass AND contype = 'f'"
        ):
            sql(f'ALTER TABLE fuel_transactions DROP CONSTRAINT "{name}"')
        with engine.begin() as db:
            for i, (raw, cur, qty) in enumerate(
                [("CN", None, 10), ("US", "US", 5), ("ZZ", None, 1), (None, None, None)], start=1
            ):
                db.execute(
                    text(
                        "INSERT INTO fuel_transactions (id, tenant_id, batch_id, source_row_order, source_vendor, "
                        "currency_raw, currency, quantity, total_amount, transaction_datetime_source, "
                        "transaction_timezone_source, provider_event_type, provider_raw) VALUES "
                        "(:i, 1, 1, :i, 'BVD', :raw, :cur, :qty, 1, '2026-01-01', 'DATE_ONLY', 'PURCHASE', '{}')"
                    ),
                    {"i": i, "raw": raw, "cur": cur, "qty": qty},
                )
        run("upgrade", "cur01_currency_iso")
        rows = sql("SELECT currency_raw, currency, quantity_unit, requires_review FROM fuel_transactions ORDER BY id")
        assert [tuple(r) for r in rows] == [
            ("CN", "CAD", "litres", False),
            ("US", "USD", "gallons", False),
            ("ZZ", None, None, True),
            (None, None, None, True),
        ]
        with pytest.raises(DBAPIError, match="ck_fuel_transactions_currency_iso"):
            sql("UPDATE fuel_transactions SET currency = 'CN' WHERE id = 1")
        run("downgrade", "py01_scenario_pay")
        sql("UPDATE fuel_transactions SET currency = 'CN' WHERE id = 1")
        run("upgrade", "cur01_currency_iso")
        assert sql("SELECT currency FROM fuel_transactions WHERE id = 1")[0][0] == "CAD"
    finally:
        engine.dispose()
