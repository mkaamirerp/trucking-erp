#!/usr/bin/env python3
"""Read-only database integrity check driven by the ownership registry (replaces scripts/db_full_audit.sh).

For the Platform database and every Tenant database it reports:
  * the Alembic revision against the single head of that track's migrations;
  * tables that are not authorized for that database (unclassified, or owned by the other side);
  * authorized tables that are missing.
Exit code 0 = clean, 1 = findings. Never writes.

  # inside the API container (env from the secrets file):
  python tools/db_integrity_check.py                        # Platform DB (DATABASE_URL)
  python tools/db_integrity_check.py --all-tenants          # + every READY company database in platform_tenants
  python tools/db_integrity_check.py --tenant-url postgresql://.../tenant_demo
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core.db_url import to_sync_pg_url  # noqa: E402
from app.db import table_ownership as reg  # noqa: E402


def _head(ini: str) -> str:
    heads = ScriptDirectory.from_config(Config(str(ROOT / ini))).get_heads()
    if len(heads) != 1:
        raise SystemExit(f"{ini}: expected exactly one head, found {heads}")
    return heads[0]


def check(url: str, side: str) -> list[str]:
    """Findings for one database. side is 'platform' or 'tenant'."""
    own_present = reg.PLATFORM_TABLES if side == "platform" else reg.TENANT_TABLES
    required = reg.PLATFORM_ACTIVE if side == "platform" else reg.TENANT_CREATED
    head = _head("alembic_platform.ini" if side == "platform" else "alembic_tenant.ini")
    engine = sa.create_engine(to_sync_pg_url(url))
    findings: list[str] = []
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("set transaction read only"))
            tables = {r[0] for r in conn.execute(sa.text("select tablename from pg_tables where schemaname = 'public'"))}
            versions = [r[0] for r in conn.execute(sa.text("select version_num from alembic_version"))] if "alembic_version" in tables else []
    finally:
        engine.dispose()
    if versions != [head]:
        findings.append(f"alembic revision {versions or 'none'} != head {head}")
    for t in sorted(tables - reg.INFRASTRUCTURE_TABLES):
        if t in own_present:
            continue
        owner = reg.owner_of(t)
        if owner is None:
            findings.append(f"unclassified table {t!r}")
        elif owner == "platform" and side == "tenant" or owner == "tenant" and side == "platform":
            findings.append(f"{owner}-owned table {t!r} found in a {side} database")
        else:
            findings.append(f"retired/historical table {t!r} still present")
    for t in sorted(required - tables):
        findings.append(f"missing table {t!r}")
    return findings


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform-url", default=os.environ.get("PLATFORM_DATABASE_URL") or os.environ.get("DATABASE_URL"))
    ap.add_argument("--tenant-url", action="append", default=[])
    ap.add_argument("--all-tenants", action="store_true")
    args = ap.parse_args()
    if not args.platform_url:
        print("DATABASE_URL (Platform) is not set", file=sys.stderr)
        return 2
    targets = [("platform", "platform", args.platform_url)]
    for u in args.tenant_url:
        targets.append((f"tenant {make_url(u).database}", "tenant", u))
    if args.all_tenants:
        engine = sa.create_engine(to_sync_pg_url(args.platform_url))
        try:
            with engine.connect() as conn:
                conn.execute(sa.text("set transaction read only"))
                names = [r[0] for r in conn.execute(sa.text("select db_name from platform_tenants where db_status = 'READY' and db_name is not null order by id"))]
        finally:
            engine.dispose()
        base = make_url(to_sync_pg_url(args.platform_url))
        for n in names:
            targets.append((f"tenant {n}", "tenant", base.set(database=n).render_as_string(hide_password=False)))
    bad = 0
    for label, side, url in targets:
        try:
            findings = check(url, side)
        except Exception as exc:  # noqa: BLE001 (report, do not crash the whole audit)
            findings = [f"cannot check: {exc.__class__.__name__}: {str(exc)[:120]}"]
        print(f"[{'FAIL' if findings else 'ok'}] {label}")
        for f in findings:
            print(f"    - {f}")
        bad += bool(findings)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
