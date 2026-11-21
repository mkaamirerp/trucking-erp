#!/usr/bin/env python3
"""Migration boundary check (CI and operators). Read-only; needs no database.

  python tools/check_migration_boundary.py            # fail on any violation / unreviewed unanalyzable operation
  python tools/check_migration_boundary.py --write-baseline
        # re-pin the reviewed baseline. ONLY after a human reviewed the new/changed files listed by the check.

What it enforces (app/db/table_ownership.py is the registry):
  * a Platform revision touches only Platform tables; a Tenant revision only Tenant tables;
  * no foreign key crosses the Platform/Tenant boundary;
  * an operation that cannot be analyzed (dynamic table name, f-string SQL, procedural SQL) fails unless its file is
    pinned by sha256 in tests/data/migration_boundary_baseline.json (so any edit or any new file re-opens review);
  * the legacy alembic/ tree, the root alembic.ini and alembic_platform/history/ must not exist (one config per database).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.migration_boundary import BASELINE_PATH, scan_repo  # noqa: E402


def problems(root: Path = ROOT) -> list[str]:
    violations, unanalyzed = scan_repo(root)
    out = list(violations)
    base = json.loads((root / BASELINE_PATH).read_text())
    pinned = base["unanalyzable_reviewed"]
    for rel, info in sorted(unanalyzed.items()):
        if rel not in pinned:
            out.append(f"{rel}: has operations that cannot be analyzed and is not in the reviewed baseline")
        elif pinned[rel]["sha256"] != info["sha256"]:
            out.append(f"{rel}: changed since it was reviewed (sha256 differs); review again and re-pin")
    for rel in sorted(set(pinned) - set(unanalyzed)):
        out.append(f"{rel}: baseline entry is stale (file removed or now fully analyzable); remove it")
    audit = json.loads((root / "tests/data/migration_boundary_audit.json").read_text())["files"]
    for rel in sorted(pinned):
        a = audit.get(rel)
        if a is None or a.get("status") != "AUDITED":
            out.append(f"{rel}: pinned but NOT AUDITED (add an entry to tests/data/migration_boundary_audit.json after review)")
        elif a["sha256"] != pinned[rel]["sha256"]:
            out.append(f"{rel}: audit entry is for a different file version; re-audit")
        for dep, digest in a.get("external_dependency", {}).items() if a else []:
            if not (root / dep).exists() or hashlib.sha256((root / dep).read_bytes()).hexdigest() != digest:
                out.append(f"{rel}: depends on {dep}, which changed since the audit; re-audit the migration")
    for rel in sorted(set(audit) - set(pinned)):
        out.append(f"{rel}: audit entry is stale (file no longer pinned)")
    # One migration configuration per database: no legacy tree may come back.
    for stray in ("alembic.ini", "alembic/versions", "alembic_platform/history"):
        if (root / stray).exists():
            out.append(f"{stray}: must not exist (one config per database: alembic_platform.ini / alembic_tenant.ini)")
    return out


def main() -> int:
    if "--write-baseline" in sys.argv:
        _, unanalyzed = scan_repo(ROOT)
        data = {
            "_note": (
                "Pinned review baseline. unanalyzable_reviewed: historical (already applied) migration files whose "
                "dynamic/raw operations the static analyzer cannot resolve; each is pinned by sha256 and was proven "
                "by building an empty database from the line (tests/test_migration_boundary_db.py). "
                "audited by tests/data/migration_boundary_audit.json."
            ),
            "unanalyzable_reviewed": {k: {"sha256": v["sha256"], "side": v["side"]} for k, v in sorted(unanalyzed.items())},
        }
        (ROOT / BASELINE_PATH).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        print(f"wrote {BASELINE_PATH}: {len(unanalyzed)} pinned files")
        return 0
    found = problems()
    for p in found:
        print("FAIL", p)
    print("migration boundary:", "FAILED" if found else "OK")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
