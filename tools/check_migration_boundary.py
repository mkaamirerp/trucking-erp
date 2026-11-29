#!/usr/bin/env python3
"""Migration boundary check (CI and operators). Read-only; needs no database.

  python tools/check_migration_boundary.py

What it enforces (app/db/table_ownership.py is the registry):
  * a Platform revision touches only Platform tables; a Tenant revision only Tenant tables;
  * no foreign key crosses the Platform/Tenant boundary;
  * every operation can be analyzed: dynamic table names, f-string SQL, DO blocks, views and procedures FAIL (no exemptions);
  * migrations do not import application code;
  * the legacy alembic/ tree, the root alembic.ini and any history directory must not exist (one config per database).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.migration_boundary import scan_repo  # noqa: E402


def problems(root: Path = ROOT) -> list[str]:
    out = scan_repo(root)
    for stray in ("alembic.ini", "alembic/versions", "alembic_platform/history"):
        if (root / stray).exists():
            out.append(f"{stray}: must not exist (one config per database: alembic_platform.ini / alembic_tenant.ini)")
    return out


def main() -> int:
    found = problems()
    for p in found:
        print("FAIL", p)
    print("migration boundary:", "FAILED" if found else "OK")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
