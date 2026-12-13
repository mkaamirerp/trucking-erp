"""Migration boundary tooling: Alembic ``include_object`` filters and a static analyzer for revision files.

Platform DB and Tenant DB are separate databases that share one SQLAlchemy ``Base.metadata``. The ownership registry
(``app.db.table_ownership``) says which database owns each table. This module enforces it in two places:

1. ``make_include_object(side)`` for ``alembic_platform/env.py`` / ``alembic_tenant/env.py``: autogenerate only sees
   tables its own database owns. A table the registry does not know raises, so a new table cannot slip through.
2. ``analyze_revision_file`` / ``check_revision_file``: reads a hand-written migration with ``ast`` (not by grep) and
   reports every table it touches, every foreign-key target, and every operation it cannot analyze. Anything that
   cannot be analyzed is a finding, never a silent pass.
"""
from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from app.db.table_ownership import (
    INFRASTRUCTURE_TABLES,
    PLATFORM_ACTIVE,
    PLATFORM_HISTORY,
    TENANT_AWAITING_APPROVAL,
    TENANT_HISTORY,
    TENANT_MODEL_AHEAD_PENDING_DESIGN,
    owner_of,
)

SIDES = ("platform", "tenant")


class MigrationBoundaryError(RuntimeError):
    pass


def _model_tables() -> set[str]:
    from app.models.base import Base

    return set(Base.metadata.tables)


# ----------------------------------------------------------------------------------------------------------------------
# 1. include_object
# ----------------------------------------------------------------------------------------------------------------------
def make_include_object(side: str):
    """Return an Alembic ``include_object`` callable for ``side`` ('platform' or 'tenant')."""
    if side not in SIDES:
        raise ValueError(side)

    def include_object(obj, name, type_, reflected, compare_to):  # noqa: ANN001 (alembic hook signature)
        if type_ == "table":
            table = name
        else:
            parent = getattr(obj, "table", None)
            if parent is None:
                return True
            table = parent.name
        owner = owner_of(table)
        if owner is None:
            raise MigrationBoundaryError(
                f"table {table!r} is not classified in app/db/table_ownership.py; "
                "add it to the Platform or Tenant list before running Alembic."
            )
        if owner == "infrastructure":
            return False
        if side == "platform":
            # Protected orphans (no model) are never auto-altered/dropped; only model-backed Platform tables.
            if table not in PLATFORM_ACTIVE:
                return False
        else:
            # Models awaiting design approval are never proposed for creation (a model is not a migration approval);
            # tables whose model is ahead of the database because the design is still moving are not compared.
            if owner != "tenant" or table in TENANT_AWAITING_APPROVAL or table in TENANT_MODEL_AHEAD_PENDING_DESIGN:
                return False
            # A reflected table with no model (managed by hand-written SQL migrations) is never proposed for dropping.
            if reflected and type_ == "table" and compare_to is None:
                return False
        # Documented limit: autogenerate compares tables, columns, nullability and types. Indexes, unique/check
        # constraints and foreign keys are authored in migrations and are NOT compared with the models.
        if type_ in ("index", "unique_constraint", "foreign_key_constraint"):
            return False
        if reflected and type_ == "column" and compare_to is None and table not in _model_tables():
            return False
        return True

    return include_object


# ----------------------------------------------------------------------------------------------------------------------
# 2. Static analysis of revision files
# ----------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Finding:
    kind: str  # 'table' | 'fk' | 'unanalyzable'
    table: str | None
    line: int
    detail: str


@dataclass
class Analysis:
    path: str
    sha256: str
    tables: dict[str, list[int]] = field(default_factory=dict)  # table -> lines (touched or created)
    fk_targets: dict[str, list[int]] = field(default_factory=dict)  # referenced table -> lines
    unanalyzable: list[Finding] = field(default_factory=list)


# op.<name> -> positions/keywords that carry a table name
_TABLE_ARG_OPS: dict[str, list[tuple[int, str]]] = {
    "create_table": [(0, "table_name")],
    "drop_table": [(0, "table_name")],
    "rename_table": [(0, "old_table_name"), (1, "new_table_name")],
    "add_column": [(0, "table_name")],
    "drop_column": [(0, "table_name")],
    "alter_column": [(0, "table_name")],
    "create_index": [(1, "table_name")],
    "drop_index": [(1, "table_name")],
    "create_unique_constraint": [(1, "table_name")],
    "create_check_constraint": [(1, "table_name")],
    "create_primary_key": [(1, "table_name")],
    "drop_constraint": [(1, "table_name")],
    "create_foreign_key": [(1, "source_table")],  # referent handled separately
    "batch_alter_table": [(0, "table_name")],
    "bulk_insert": [(0, "table")],
    "create_table_comment": [(0, "table_name")],
    "drop_table_comment": [(0, "table_name")],
    "create_exclude_constraint": [(1, "table_name")],
}
# op.<name> calls that name no table at all.
_NO_TABLE_OPS = {
    "get_bind", "get_context", "f", "inline_literal", "run_async", "invoke", "execute",
    "create_sequence", "drop_sequence",
}
# Operations on objects below a table that carry table info we cannot see by name, plus batch members.
_BATCH_MEMBER_OPS = {
    "add_column", "drop_column", "alter_column", "create_index", "drop_index", "create_unique_constraint",
    "create_foreign_key", "create_check_constraint", "create_primary_key", "drop_constraint",
}

_ID = r'(?:"[^"]+"|[A-Za-z_][A-Za-z0-9_]*)(?:\.(?:"[^"]+"|[A-Za-z_][A-Za-z0-9_]*))?'
_SQL_TABLE_PATTERNS = [
    re.compile(r"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(" + _ID + ")", re.I),
    re.compile(r"^\s*CREATE\s+(?:UNLOGGED\s+|TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(" + _ID + ")", re.I),
    re.compile(r"^\s*DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(" + _ID + ")", re.I),
    re.compile(r"^\s*INSERT\s+INTO\s+(" + _ID + ")", re.I),
    re.compile(r"^\s*UPDATE\s+(?:ONLY\s+)?(" + _ID + ")", re.I),
    re.compile(r"^\s*DELETE\s+FROM\s+(?:ONLY\s+)?(" + _ID + ")", re.I),
    re.compile(r"^\s*TRUNCATE\s+(?:TABLE\s+)?(?:ONLY\s+)?(" + _ID + ")", re.I),
    re.compile(
        r"^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?(?:" + _ID + r"\s+)?ON\s+(?:ONLY\s+)?("
        + _ID + ")",
        re.I,
    ),
    re.compile(r"^\s*COMMENT\s+ON\s+(?:TABLE|COLUMN)\s+(" + _ID + ")", re.I),
    # CREATE [CONSTRAINT] TRIGGER name BEFORE|AFTER|INSTEAD OF <events> ON <table> ...
    re.compile(r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:CONSTRAINT\s+)?TRIGGER\s+\S+\s+(?:BEFORE|AFTER|INSTEAD\s+OF)\s+.*?\sON\s+(" + _ID + ")", re.I | re.S),
]
_SQL_NO_TABLE = re.compile(
    r"^\s*(?:DROP\s+(?:INDEX|SEQUENCE|TYPE|CONSTRAINT|FUNCTION|TRIGGER)|CREATE\s+(?:OR\s+REPLACE\s+)?(?:SEQUENCE|TYPE|EXTENSION|FUNCTION)|ALTER\s+(?:SEQUENCE|TYPE)|"
    r"SELECT|SET\s|SHOW\s|LOCK\s+TABLE|RESET\s)",
    re.I,
)
_SQL_REFERENCES = re.compile(r"\bREFERENCES\s+(" + _ID + ")", re.I)


def _unquote(ident: str) -> str:
    ident = ident.strip()
    if "." in ident:
        ident = ident.split(".")[-1]
    return ident.strip('"')


def _split_sql(sql: str) -> list[str]:
    return [s for s in (part.strip() for part in sql.split(";")) if s]


class _Visitor(ast.NodeVisitor):
    def __init__(self, path: str, source: str):
        self.a = Analysis(path=path, sha256=hashlib.sha256(source.encode()).hexdigest())
        self.consts: dict[str, str] = {}
        self._batch_names: dict[str, str] = {}

    # -- constant resolution
    def _const(self, node: ast.AST | None) -> str | None:
        if node is None:
            return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.consts.get(node.id)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = self._const(node.left), self._const(node.right)
            if left is not None and right is not None:
                return left + right
        return None

    def _touch(self, table: str, line: int) -> None:
        self.a.tables.setdefault(_unquote(table), []).append(line)

    def _fk(self, target: str, line: int) -> None:
        self.a.fk_targets.setdefault(_unquote(target), []).append(line)

    def _bad(self, line: int, detail: str) -> None:
        self.a.unanalyzable.append(Finding("unanalyzable", None, line, detail))

    # -- module-level constants
    def visit_Assign(self, node: ast.Assign) -> None:
        val = self._const(node.value)
        if val is not None:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    self.consts[t.id] = val
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        val = self._const(node.value)
        if val is not None and isinstance(node.target, ast.Name):
            self.consts[node.target.id] = val
        self.generic_visit(node)

    # -- `with op.batch_alter_table("t") as batch:` registers `batch` as bound to t
    def visit_With(self, node: ast.With) -> None:
        for item in node.items:
            ctx = item.context_expr
            if (
                isinstance(ctx, ast.Call)
                and isinstance(ctx.func, ast.Attribute)
                and ctx.func.attr == "batch_alter_table"
                and isinstance(item.optional_vars, ast.Name)
            ):
                table = self._const(ctx.args[0]) if ctx.args else self._kw(ctx, "table_name")
                if table:
                    self._batch_names[item.optional_vars.id] = table
        self.generic_visit(node)

    def _kw(self, call: ast.Call, name: str) -> str | None:
        for kw in call.keywords:
            if kw.arg == name:
                return self._const(kw.value)
        return None

    def _kw_node(self, call: ast.Call, name: str) -> ast.AST | None:
        for kw in call.keywords:
            if kw.arg == name:
                return kw.value
        return None

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (func.id if isinstance(func, ast.Name) else None)
        base = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else None

        if name in ("ForeignKey", "ForeignKeyConstraint"):
            self._handle_fk(node, name)
        elif name == "execute":
            self._handle_execute(node)
        elif base == "op" and name in _TABLE_ARG_OPS:
            self._handle_table_op(node, name)
        elif base in self._batch_names and name in _BATCH_MEMBER_OPS:
            self._touch(self._batch_names[base], node.lineno)
            if name == "create_foreign_key":
                ref = self._const(node.args[1]) if len(node.args) > 1 else self._kw(node, "referent_table")
                if ref:
                    self._fk(ref, node.lineno)
                else:
                    self._bad(node.lineno, "batch create_foreign_key with unresolvable referent table")
        elif base == "op" and name not in _NO_TABLE_OPS and name not in ("batch_alter_table",):
            if name and name not in _TABLE_ARG_OPS:
                self._bad(node.lineno, f"op.{name}(...) is not a known operation; cannot determine tables touched")
        self.generic_visit(node)

    def _handle_table_op(self, node: ast.Call, name: str) -> None:
        for pos, kw in _TABLE_ARG_OPS[name]:
            arg = node.args[pos] if len(node.args) > pos else self._kw_node(node, kw)
            table = self._const(arg)
            if table is None:
                self._bad(node.lineno, f"op.{name}: table name is not a literal or module constant")
            else:
                self._touch(table, node.lineno)
        if name == "create_foreign_key":
            arg = node.args[2] if len(node.args) > 2 else self._kw_node(node, "referent_table")
            ref = self._const(arg)
            if ref is None:
                self._bad(node.lineno, "op.create_foreign_key: referent table is not a literal")
            else:
                self._fk(ref, node.lineno)

    def _handle_fk(self, node: ast.Call, name: str) -> None:
        if name == "ForeignKey":
            target = self._const(node.args[0]) if node.args else None
            if target is None:
                self._bad(node.lineno, "ForeignKey target is not a literal string")
            elif "." in target:
                self._fk(target.rsplit(".", 1)[0], node.lineno)
            else:
                self._bad(node.lineno, f"ForeignKey target {target!r} has no table part")
            return
        # ForeignKeyConstraint(cols, [refcols...])
        refs = node.args[1] if len(node.args) > 1 else self._kw_node(node, "refcolumns")
        if isinstance(refs, (ast.List, ast.Tuple)):
            for el in refs.elts:
                target = self._const(el)
                if target and "." in target:
                    self._fk(target.rsplit(".", 1)[0], node.lineno)
                else:
                    self._bad(node.lineno, "ForeignKeyConstraint refcolumn is not a literal 'table.column'")
        else:
            self._bad(node.lineno, "ForeignKeyConstraint refcolumns are not a literal list")

    def _sql_text(self, arg: ast.AST | None) -> str | None:
        # sa.text("...").bindparams(...) -> look at the text() call
        while isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "bindparams":
            arg = arg.func.value
        if isinstance(arg, ast.Call) and isinstance(arg.func, (ast.Attribute, ast.Name)):
            fname = arg.func.attr if isinstance(arg.func, ast.Attribute) else arg.func.id
            if fname == "text" and arg.args:
                return self._const(arg.args[0])
            return None
        return self._const(arg)

    def _handle_execute(self, node: ast.Call) -> None:
        if not node.args:
            return
        sql = self._sql_text(node.args[0])
        if sql is None:
            self._bad(node.lineno, "execute(): SQL is not a literal string (f-string, variable or expression)")
            return
        if re.search(r"\bDO\s+(?:\$|LANGUAGE)|\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:PROCEDURE|VIEW|MATERIALIZED)\b", sql, re.I):
            self._bad(node.lineno, "execute(): DO block / procedure / view cannot be analyzed")
            return
        # dollar-quoted function bodies cannot reach another database; only the statement shape is checked
        sql = re.sub(r"\$\$.*?\$\$", "$$BODY$$", sql, flags=re.S)
        for stmt in _split_sql(sql):
            matched = False
            for pat in _SQL_TABLE_PATTERNS:
                m = pat.match(stmt)
                if m:
                    self._touch(m.group(1), node.lineno)
                    matched = True
                    break
            if not matched and not _SQL_NO_TABLE.match(stmt):
                self._bad(node.lineno, f"execute(): statement not recognized: {stmt[:60]!r}")
            if re.match(r"^\s*DROP\s+TABLE", stmt, re.I):
                for extra in re.findall(r",\s*(" + _ID + ")", stmt.split("CASCADE")[0]):
                    self._touch(extra, node.lineno)
            for ref in _SQL_REFERENCES.findall(stmt):
                self._fk(ref, node.lineno)


def analyze_revision_file(path: str | Path) -> Analysis:
    p = Path(path)
    source = p.read_text(encoding="utf-8")
    visitor = _Visitor(str(p), source)
    visitor.visit(ast.parse(source, filename=str(p)))
    return visitor.a


def check_analysis(analysis: Analysis, side: str) -> list[str]:
    """Return violation messages for a revision file on ``side`` ('platform' or 'tenant'). Empty list = clean."""
    own = PLATFORM_HISTORY if side == "platform" else TENANT_HISTORY
    other_label = "Tenant" if side == "platform" else "Platform"
    problems: list[str] = []
    for table, lines in sorted(analysis.tables.items()):
        if table in INFRASTRUCTURE_TABLES:
            continue
        if table in own:
            continue
        owner = owner_of(table)
        where = f"{analysis.path}:{lines[0]}"
        if owner is None:
            problems.append(f"{where}: touches unclassified table {table!r} (add it to app/db/table_ownership.py)")
        else:
            problems.append(f"{where}: {side} migration touches {other_label} table {table!r}")
    for target, lines in sorted(analysis.fk_targets.items()):
        if target in INFRASTRUCTURE_TABLES or target in own:
            continue
        owner = owner_of(target)
        problems.append(
            f"{analysis.path}:{lines[0]}: foreign key to {target!r} "
            + ("(unclassified)" if owner is None else f"crosses into the {other_label} database")
        )
    return problems


def unanalyzable_findings(analysis: Analysis) -> list[str]:
    return [f"{analysis.path}:{f.line}: {f.detail}" for f in analysis.unanalyzable]


def revision_files(directory: str | Path) -> Iterable[Path]:
    d = Path(directory)
    return sorted(p for p in d.glob("*.py") if p.name != "__init__.py")


# ----------------------------------------------------------------------------------------------------------------------
# 3. Whole-repo scan + frozen baseline (used by tests/test_migration_boundary_static.py and tools/check_migration_boundary.py)
# ----------------------------------------------------------------------------------------------------------------------
TRACKS: dict[str, tuple[str, ...]] = {
    "platform": ("alembic_platform/versions",),
    # the tenant line keeps shared DDL helpers next to env.py (alembic_tenant/*_ddl.py); they are part of the line.
    "tenant": ("alembic_tenant/versions", "alembic_tenant"),
}


def track_files(root: Path, side: str) -> list[Path]:
    files: list[Path] = []
    for d in TRACKS[side]:
        files += [p for p in revision_files(root / d) if p.name != "env.py"]
    return files


def _rel(root: Path, p: Path) -> str:
    return str(p.relative_to(root))


def scan_repo(root: str | Path) -> list[str]:
    """Every problem in the migration tracks (empty list = clean): boundary violations, operations that cannot be
    analyzed (no exemptions), and migrations importing application code (history must not depend on live code)."""
    root = Path(root)
    problems: list[str] = []
    for side in SIDES:
        for p in track_files(root, side):
            a = analyze_revision_file(p)
            a.path = _rel(root, p)
            problems += check_analysis(a, side)
            problems += unanalyzable_findings(a)
            for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                mod = None
                if isinstance(node, ast.ImportFrom) and node.level == 0:
                    mod = node.module or ""
                elif isinstance(node, ast.Import):
                    mod = next((n.name for n in node.names if n.name.split(".")[0] == "app"), None)
                if mod and mod.split(".")[0] == "app":
                    problems.append(f"{a.path}:{node.lineno}: migration imports application code ({mod}); history must not depend on live code")
    return problems
