"""Catalog fingerprint of a set of tables: columns, constraints, indexes, sequences (read-only, pure catalog queries).

Used to prove that a database built by Alembic from empty has the same schema objects as an approved reference, without
ever copying a database: the reference is a checked-in JSON fingerprint (tests/data/*.json) captured read-only.
"""
from __future__ import annotations

import json
import re
from typing import Iterable

_COLUMNS = """
select c.relname as t, a.attname as n, format_type(a.atttypid, a.atttypmod) as ty, a.attnotnull as nn,
       pg_get_expr(d.adbin, d.adrelid) as df, a.attidentity::text as idn, a.attgenerated::text as gen
from pg_attribute a join pg_class c on c.oid = a.attrelid join pg_namespace n on n.oid = c.relnamespace
left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
where n.nspname = 'public' and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped and c.relname = any(:tables)
order by c.relname, a.attname
"""
_CONSTRAINTS = """
select c.relname as t, k.conname as n, k.contype::text as ty, pg_get_constraintdef(k.oid) as df
from pg_constraint k join pg_class c on c.oid = k.conrelid join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relname = any(:tables)
order by c.relname, k.conname
"""
_INDEXES = """
select tablename as t, indexname as n, indexdef as df from pg_indexes
where schemaname = 'public' and tablename = any(:tables) order by tablename, indexname
"""
_SEQUENCES = """
select s.sequencename as n, s.data_type::regtype::text as ty, s.start_value::text as st, s.min_value::text as mn,
       s.max_value::text as mx, s.increment_by::text as inc, s.cycle as cy,
       (select c.relname || '.' || a.attname from pg_depend d join pg_class c on c.oid = d.refobjid
         join pg_attribute a on a.attrelid = d.refobjid and a.attnum = d.refobjsubid
         where d.objid = (quote_ident(s.schemaname) || '.' || quote_ident(s.sequencename))::regclass
           and d.deptype in ('a','i') limit 1) as owned_by
from pg_sequences s where s.schemaname = 'public'
order by s.sequencename
"""


def _norm(sql: str | None) -> str | None:
    if sql is None:
        return None
    return re.sub(r"\s+", " ", sql.replace("public.", "")).strip()


def fingerprint(conn, tables: Iterable[str]) -> dict:
    """conn: a SQLAlchemy Connection. Returns a JSON-serialisable dict keyed by section."""
    from sqlalchemy import text

    tbls = sorted(set(tables))

    def q(sql: str) -> list[dict]:
        params = {"tables": tbls} if ":tables" in sql else {}
        return [dict(r._mapping) for r in conn.execute(text(sql), params)]

    cols = {f'{r["t"]}.{r["n"]}': [r["ty"], r["nn"], _norm(r["df"]), r["idn"], r["gen"]] for r in q(_COLUMNS)}
    cons = {f'{r["t"]}.{r["n"]}': [r["ty"], _norm(r["df"])] for r in q(_CONSTRAINTS)}
    idx = {f'{r["t"]}.{r["n"]}': _norm(r["df"]) for r in q(_INDEXES)}
    seqs = {
        r["n"]: [r["ty"], r["st"], r["mn"], r["mx"], r["inc"], r["cy"], r["owned_by"]]
        for r in q(_SEQUENCES)
        if r["owned_by"] and r["owned_by"].split(".")[0] in tbls
    }
    return {"columns": cols, "constraints": cons, "indexes": idx, "sequences": seqs}


def dumps(fp: dict) -> str:
    return json.dumps(fp, indent=1, sort_keys=True) + "\n"
