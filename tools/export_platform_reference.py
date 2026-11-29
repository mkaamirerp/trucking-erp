#!/usr/bin/env python3
"""Export the Platform reference data that every fresh Platform install must start with (read-only).

Global broker reference: global_booking_brokers (+ aliases, domains, known senders). Rows with id below --min-id are
automated-test leftovers (names like 'Pytest Promo Verify', 'S d70fe3a2776a', '.invalid' addresses) and are NOT exported.
Operational history (audit events, duplicate candidates, merge previews) is not reference data and is not exported.

  DATABASE_URL=... python tools/export_platform_reference.py [--min-id 38] [--out seed/platform/global_booking_brokers.json]
Reload with:  python -m app.scripts.seed_platform_reference
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa  # noqa: E402

from app.core.db_url import to_sync_pg_url  # noqa: E402

TABLES = (
    ("global_booking_brokers", "id"),
    ("global_booking_broker_aliases", "global_broker_id"),
    ("global_booking_broker_domains", "global_broker_id"),
    ("global_booking_broker_known_senders", "global_broker_id"),
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-id", type=int, default=38)
    ap.add_argument("--out", default=str(ROOT / "seed/platform/global_booking_brokers.json"))
    args = ap.parse_args()
    engine = sa.create_engine(to_sync_pg_url(os.environ["DATABASE_URL"]))
    data: dict[str, list[dict]] = {}
    with engine.connect() as c:
        c.execute(sa.text("set transaction read only"))
        for table, key in TABLES:
            rows = c.execute(
                sa.text(f"select * from {table} where {key} >= :m and "
                        + ("merged_into_global_broker_id is null and canonical_status = 'approved'" if table == "global_booking_brokers" else "true")
                        + " order by id"),
                {"m": args.min_id},
            ).mappings().all()
            data[table] = [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()} for r in rows]
    Path(args.out).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print({t: len(r) for t, r in data.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
