#!/usr/bin/env python3
"""Wrap Alembic on laptop host — runs local_db_guard first. Does not replace tenant_upgrade_head.sh on EC2."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GUARD = REPO_ROOT / "scripts" / "git_safety" / "local_db_guard.py"


def main() -> int:
    g = subprocess.run([sys.executable, str(GUARD)], cwd=REPO_ROOT)
    if g.returncode != 0:
        return g.returncode
    if len(sys.argv) < 2:
        print("Usage: local_alembic_wrapper.py <alembic args...>", file=sys.stderr)
        return 2
    cmd = [sys.executable, "-m", "alembic", *sys.argv[1:]]
    return subprocess.run(cmd, cwd=REPO_ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
