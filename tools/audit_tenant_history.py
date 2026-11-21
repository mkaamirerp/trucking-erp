#!/usr/bin/env python3
"""Replay the Tenant migration chain one revision at a time on a DISPOSABLE database and record what really runs.

The static analyzer cannot resolve dynamic table names or f-string SQL in some historical revisions. This replay does
not rely on the final schema: after EVERY revision it records the tables that exist and every SQL statement executed,
then flags anything outside the expected vocabulary (cross-database objects, roles, extensions, COPY, procedural code).

Refuses to run unless the database name starts with ``audit_`` and TRUCKERP_ALLOW_DISPOSABLE=1 (never a real database).

  ALEMBIC_TENANT_DATABASE_URL=postgresql+asyncpg://.../audit_x TRUCKERP_ALLOW_DISPOSABLE=1 \
      python tools/audit_tenant_history.py --out report.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.engine import Engine, make_url  # noqa: E402

from app.db import table_ownership as reg  # noqa: E402
from app.db.migration_boundary import _SQL_TABLE_PATTERNS, _unquote  # noqa: E402

# statement kinds that are always fatal for a tenant migration
FATAL = re.compile(
    r"^\s*(CREATE\s+DATABASE|DROP\s+DATABASE|ALTER\s+DATABASE|CREATE\s+(ROLE|USER)|DROP\s+(ROLE|USER)|ALTER\s+(ROLE|USER|SYSTEM)|"
    r"GRANT|REVOKE|COPY\b|SET\s+ROLE|SET\s+SESSION\s+AUTHORIZATION|CREATE\s+EXTENSION|DROP\s+EXTENSION|CREATE\s+SERVER|"
    r"CREATE\s+PUBLICATION|CREATE\s+SUBSCRIPTION|DROP\s+SCHEMA|CREATE\s+SCHEMA)",
    re.I,
)
KIND = re.compile(
    r"^\s*(CREATE\s+(?:UNIQUE\s+)?INDEX|CREATE\s+TABLE|CREATE\s+SEQUENCE|CREATE\s+TYPE|CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION|"
    r"CREATE\s+(?:OR\s+REPLACE\s+)?TRIGGER|CREATE\s+(?:OR\s+REPLACE\s+)?VIEW|ALTER\s+TABLE|ALTER\s+SEQUENCE|ALTER\s+TYPE|"
    r"DROP\s+TABLE|DROP\s+INDEX|DROP\s+SEQUENCE|DROP\s+TYPE|DROP\s+TRIGGER|DROP\s+FUNCTION|DROP\s+VIEW|DROP\s+CONSTRAINT|"
    r"INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE|SELECT|COMMENT\s+ON|DO\b|SET\b|SHOW\b|LOCK\b|WITH\b|CREATE\s+POLICY|"
    r"ALTER\s+POLICY|DROP\s+POLICY|ALTER\s+INDEX|REINDEX|ANALYZE|VACUUM|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE)",
    re.I,
)
DESTRUCTIVE = re.compile(r"^\s*(DROP\s+TABLE|DELETE\s+FROM|TRUNCATE|UPDATE|ALTER\s+TABLE\s+\S+\s+DROP\s+COLUMN)", re.I)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    url = os.environ.get("ALEMBIC_TENANT_DATABASE_URL", "")
    name = make_url(url).database or ""
    if os.environ.get("TRUCKERP_ALLOW_DISPOSABLE") != "1" or not name.startswith("audit_"):
        print("REFUSED: needs TRUCKERP_ALLOW_DISPOSABLE=1 and a database named audit_*", file=sys.stderr)
        return 2

    cfg = Config(str(ROOT / "alembic_tenant.ini"))
    script = ScriptDirectory.from_config(cfg)
    order = [r.revision for r in reversed(list(script.walk_revisions("base", "heads")))]
    files = {r.revision: Path(r.path).name for r in script.walk_revisions("base", "heads")}

    current = {"rev": None}
    log: dict[str, list[str]] = defaultdict(list)

    @event.listens_for(Engine, "before_cursor_execute")
    def _capture(conn, cursor, statement, parameters, context, executemany):  # noqa: ARG001
        if current["rev"]:
            log[current["rev"]].append(statement)

    sync = sa.create_engine(url.replace("+asyncpg", "+psycopg2"))

    def tables() -> set[str]:
        with sync.connect() as c:
            return {r[0] for r in c.execute(sa.text("select tablename from pg_tables where schemaname='public'"))}

    report: dict = {"revisions": {}, "fatal": [], "unclassified_tables": [], "platform_tables_seen": []}
    prev = tables()
    for rev in order:
        current["rev"] = rev
        command.upgrade(cfg, rev)
        now = tables()
        stmts = [s for s in log[rev] if "alembic_version" not in s]
        kinds = Counter()
        for s in stmts:
            m = KIND.match(s)
            kinds[re.sub(r"\s+", " ", m.group(1).upper()) if m else "OTHER"] += 1
            if FATAL.match(s):
                report["fatal"].append({"revision": rev, "sql": s[:200]})
        foreign_targets = []
        for st in stmts:
            for pat in _SQL_TABLE_PATTERNS:
                m = pat.match(st)
                if m:
                    t = _unquote(m.group(1))
                    if reg.owner_of(t) not in ("tenant", "infrastructure"):
                        foreign_targets.append({"table": t, "sql": st[:120]})
                    break
        if foreign_targets:
            report.setdefault("foreign_statement_targets", []).append({"revision": rev, "targets": foreign_targets})
        created, dropped = sorted(now - prev), sorted(prev - now)
        bad_platform = sorted(t for t in now if t in reg.PLATFORM_HISTORY)
        unclassified = sorted(t for t in now if reg.owner_of(t) is None)
        if bad_platform:
            report["platform_tables_seen"].append({"revision": rev, "tables": bad_platform})
        if unclassified:
            report["unclassified_tables"].append({"revision": rev, "tables": unclassified})
        report["revisions"][rev] = {
            "file": files[rev],
            "statements": len(stmts),
            "kinds": dict(kinds),
            "destructive": sum(1 for s in stmts if DESTRUCTIVE.match(s)),
            "tables_created": created,
            "tables_dropped": dropped,
            "unparsed_statements": [s[:160] for s in stmts if not KIND.match(s)][:5],
        }
        prev = now
    current["rev"] = None
    Path(args.out).write_text(json.dumps(report, indent=1, sort_keys=True))
    print(
        f"replayed {len(order)} revisions; fatal={len(report['fatal'])} platform_tables_seen={len(report['platform_tables_seen'])} "
        f"unclassified={len(report['unclassified_tables'])} foreign_targets={len(report.get('foreign_statement_targets', []))}"
    )
    return 1 if (report["fatal"] or report["platform_tables_seen"] or report["unclassified_tables"] or report.get("foreign_statement_targets")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
