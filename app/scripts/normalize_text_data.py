"""Apply FIELD_RULES (app/services/text_normalize.py) to data already saved.

    python -m app.scripts.normalize_text_data --tenant-database tenant_demo            # dry run: lists, writes nothing
    python -m app.scripts.normalize_text_data --tenant-database tenant_demo --apply

Runs on that company database and on the platform database (DATABASE_URL). Approved and rejected applications are
locked and skipped; snapshots, agreements and frozen terms are not in FIELD_RULES. A value that cannot be read (a bad
postal code) is listed and left as it is.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter
from typing import Any, Iterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.services import text_normalize as tn

_PLATFORM_PREFIXES = ("platform_", "global_booking_")


def differences(old: Any, new: Any, path: str) -> Iterator[tuple[str, Any, Any]]:
    """(field path, old, new) for every leaf that differs. NULL and "" are the same."""
    if isinstance(old, dict):
        for key, value in old.items():
            yield from differences(value, new.get(key), f"{path}.{key}")
    elif isinstance(old, list):
        for i, value in enumerate(old):
            yield from differences(value, new[i], f"{path}[{i}]")
    elif (old or "") != (new or ""):
        yield path, old, new


def row_changes(table: str, row: dict) -> tuple[dict, list[tuple[str, Any, Any]], list[tuple[str, str]]]:
    """({column: new value}, [(field, old, new)], [(field, why it cannot be changed)]) for one stored row."""
    if table == "person_applications" and row.get("status") in tn.LOCKED_APPLICATION_STATUSES:
        return {}, [], []
    new, failures = tn.normalize_row(table, row)
    columns, documents = tn.TABLES[table]
    updates: dict = {}
    listed: list[tuple[str, Any, Any]] = []
    for column in [*columns, *documents]:
        found = list(differences(row.get(column), new.get(column), column))
        if found:
            updates[column] = new[column]
            listed += found
    return updates, listed, failures


async def run_database(name: str, url: str, tables: list[str], apply: bool) -> tuple[list, list]:
    listed: list[tuple[str, str, Any, str, Any, Any]] = []
    unreadable: list[str] = []
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        for table in tables:
            found = await conn.execute(
                text("SELECT column_name FROM information_schema.columns "
                     "WHERE table_schema = 'public' AND table_name = :t"),
                {"t": table},
            )
            present = set(found.scalars().all())
            if not present:
                continue
            columns, documents = tn.TABLES[table]
            ruled = [c for c in [*columns, *documents] if c in present]
            extra = [c for c in ("status", "country", "address_country", "country_code") if c in present]
            rows = await conn.execute(
                text(f"SELECT id, {', '.join(dict.fromkeys(ruled + extra))} FROM {table} ORDER BY id")
            )
            for row in rows.mappings().all():
                updates, changes, failures = row_changes(table, dict(row))
                listed += [(name, table, row["id"], *change) for change in changes]
                unreadable += [f"{name}  {table}  id={row['id']}  {field}: {why}" for field, why in failures]
                if apply and updates:
                    sets = ", ".join(
                        f"{c} = CAST(:{c} AS jsonb)" if c in documents else f"{c} = :{c}" for c in updates
                    )
                    if "updated_at" in present:
                        sets += ", updated_at = now()"
                    values = {c: json.dumps(v) if c in documents else v for c, v in updates.items()}
                    await conn.execute(text(f"UPDATE {table} SET {sets} WHERE id = :id"), {**values, "id": row["id"]})
    await engine.dispose()
    return listed, unreadable


async def run(tenant_database: str, apply: bool) -> None:
    url = os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+asyncpg://", 1)
    base, platform_database = url.rsplit("/", 1)
    platform = [t for t in tn.TABLES if t.startswith(_PLATFORM_PREFIXES)]
    company = [t for t in tn.TABLES if t not in platform]
    listed, unreadable = await run_database(tenant_database, f"{base}/{tenant_database}", company, apply)
    more, more_unreadable = await run_database(platform_database, url, platform, apply)
    listed += more
    unreadable += more_unreadable

    print(f"{'APPLIED' if apply else 'DRY RUN (nothing written)'}: {len(listed)} values")
    for database, table, row_id, field, old, new in listed:
        print(f"  {database}  {table}  id={row_id}  {field}: {old!r} -> {new!r}")
    print("Counts per field:")
    counts = Counter((r[0], r[1], r[3].split("[")[0]) for r in listed)
    for (database, table, field), n in sorted(counts.items()):
        print(f"  {database}  {table}.{field}: {n}")
    print(f"Left as they are because they cannot be read: {len(unreadable)}")
    for line in unreadable:
        print(f"  {line}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant-database", required=True, help="company database name, e.g. tenant_demo")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="list the changes (default)")
    mode.add_argument("--apply", action="store_true", help="write the changes")
    args = parser.parse_args()
    asyncio.run(run(args.tenant_database, args.apply))


if __name__ == "__main__":
    main()
