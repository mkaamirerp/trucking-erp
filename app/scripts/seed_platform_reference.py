"""Load the Platform reference data into a Platform database (run after every fresh install; safe to re-run).

Reads seed/platform/global_booking_brokers.json (exported with tools/export_platform_reference.py) and inserts the global
broker reference rows (brokers, aliases, domains, known senders) with their original ids. Existing rows are never changed
(ON CONFLICT DO NOTHING), so operator edits survive a re-run. Sequences are moved past the loaded ids.

  python -m app.scripts.seed_platform_reference          # uses DATABASE_URL
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import sqlalchemy as sa

from app.core.db_url import to_sync_pg_url

SEED_FILE = Path(__file__).resolve().parents[2] / "seed" / "platform" / "global_booking_brokers.json"
# parents first (foreign keys): brokers, then their aliases / domains / known senders
ORDER = (
    "global_booking_brokers",
    "global_booking_broker_aliases",
    "global_booking_broker_domains",
    "global_booking_broker_known_senders",
)


def seed(conn: sa.Connection, seed_file: Path = SEED_FILE) -> dict[str, int]:
    data = json.loads(seed_file.read_text())
    inserted: dict[str, int] = {}
    for table in ORDER:
        rows = data.get(table, [])
        n = 0
        for row in rows:
            cols = ", ".join(row)
            params = ", ".join(f":{c}" for c in row)
            res = conn.execute(sa.text(f"INSERT INTO {table} ({cols}) VALUES ({params}) ON CONFLICT DO NOTHING"), row)
            n += res.rowcount or 0
        inserted[table] = n
        conn.execute(
            sa.text(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), GREATEST((SELECT COALESCE(MAX(id), 1) FROM {table}), 1))"
            )
        )
    return inserted


def main() -> int:
    url = os.environ.get("PLATFORM_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    engine = sa.create_engine(to_sync_pg_url(url))
    try:
        with engine.begin() as conn:
            print("platform reference seed inserted:", seed(conn))
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
