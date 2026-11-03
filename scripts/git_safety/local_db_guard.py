#!/usr/bin/env python3
"""Block laptop-host Alembic / DB tools from production-like URLs. Does not alter EC2 startup."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_GIT_SAFETY = Path(__file__).resolve().parent
sys.path.insert(0, str(_GIT_SAFETY))

from lib import check_local_db_urls, eprint, is_authoritative_api_container, local_laptop_host_context


def main() -> int:
    if is_authoritative_api_container():
        print("local_db_guard: skip (authoritative API container at /app)")
        return 0

    if not local_laptop_host_context():
        print("local_db_guard: skip (not laptop-host context)")
        return 0

    # Optional: block fetching prod SSM from laptop
    if os.environ.get("AWS_EXECUTION_ENV") or os.environ.get("TRUCKERP_ALLOW_SSM_FETCH") == "1":
        pass
    elif os.environ.get("TRUCKERP_BLOCK_SSM", "1") == "1":
        for key, val in os.environ.items():
            if "SSM" in key and "/truckerp/prod" in (val or ""):
                eprint(f"BLOCK — {key} references production SSM path")
                return 1

    allow_stack = os.environ.get("TRUCKERP_LOCAL_STACK", "").strip() in ("1", "yes", "true")
    env = dict(os.environ)
    if allow_stack:
        env.setdefault(
            "TRUCKERP_LOCAL_DB_ALLOW_HOSTS",
            "127.0.0.1,localhost,truckerp-postgres",
        )
    else:
        env.setdefault("TRUCKERP_LOCAL_DB_ALLOW_HOSTS", "127.0.0.1,localhost")

    issues = check_local_db_urls(env)
    if issues:
        eprint("BLOCK — local database safety:")
        for i in issues:
            eprint(f"  - {i}")
        eprint(
            "Use C:\\ERP\\Truck_erp\\docker-compose.local.yml only. "
            "Run tenant migrations inside truckerp-api container when possible."
        )
        return 1

    print("local_db_guard: PASS (laptop-host URLs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
