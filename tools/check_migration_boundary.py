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
  * the legacy alembic/ tree is frozen: no new, removed or edited file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.migration_boundary import BASELINE_PATH, legacy_hashes, scan_repo  # noqa: E402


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
    legacy = legacy_hashes(root)
    frozen = base["legacy_alembic_frozen"]
    for name in sorted(set(legacy) | set(frozen)):
        if legacy.get(name) != frozen.get(name):
            out.append(f"alembic/versions/{name}: legacy tree is frozen (added, removed or edited)")
    return out


def main() -> int:
    if "--write-baseline" in sys.argv:
        _, unanalyzed = scan_repo(ROOT)
        data = {
            "_note": (
                "Pinned review baseline. unanalyzable_reviewed: historical (already applied) migration files whose "
                "dynamic/raw operations the static analyzer cannot resolve; each is pinned by sha256 and was proven "
                "by building an empty database from the line (tests/test_migration_boundary_db.py). "
                "legacy_alembic_frozen: the retired alembic/ tree; any change fails."
            ),
            "unanalyzable_reviewed": {k: {"sha256": v["sha256"], "side": v["side"]} for k, v in sorted(unanalyzed.items())},
            "legacy_alembic_frozen": legacy_hashes(ROOT),
        }
        (ROOT / BASELINE_PATH).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        print(f"wrote {BASELINE_PATH}: {len(unanalyzed)} pinned files, {len(data['legacy_alembic_frozen'])} legacy files")
        return 0
    found = problems()
    for p in found:
        print("FAIL", p)
    print("migration boundary:", "FAILED" if found else "OK")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
