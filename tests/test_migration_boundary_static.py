"""Platform/Tenant migration boundary: registry, include_object filter, static migration analysis, legacy freeze.

No database needed (runs on demo and in CI). Database-backed proof (empty builds, autogenerate, provisioning) is in
tests/test_migration_boundary_db.py, which runs under `tools/run_tests.sh --throwaway`.
"""
from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from app.db import table_ownership as reg
from app.db.migration_boundary import (
    MigrationBoundaryError,
    analyze_revision_file,
    check_analysis,
    make_include_object,
    scan_repo,
    unanalyzable_findings,
)
from tools.check_migration_boundary import problems

ROOT = Path(__file__).resolve().parents[1]


# ---- registry -------------------------------------------------------------------------------------------------------
def test_registry_has_no_overlap_and_expected_counts():
    assert not (reg.PLATFORM_HISTORY & reg.TENANT_HISTORY)
    assert len(reg.PLATFORM_ACTIVE) == 28
    assert len(reg.PLATFORM_PROTECTED) == 7
    assert len(reg.PLATFORM_TABLES) == 35
    assert reg.PLATFORM_CREATED_ONLY_BY_LEGACY <= reg.PLATFORM_ACTIVE


def test_every_model_table_is_classified_and_foreign_keys_stay_inside_one_database():
    import app.models  # noqa: F401
    from app.models.base import Base

    unclassified = sorted(t for t in Base.metadata.tables if reg.owner_of(t) is None)
    assert not unclassified, f"unclassified model tables: {unclassified}"
    # every model-backed Platform table is on the ACTIVE list; protected orphans have no model
    platform_models = {t for t in Base.metadata.tables if reg.owner_of(t) == "platform"}
    assert platform_models == set(reg.PLATFORM_ACTIVE)
    crossing = []
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            a, b = reg.owner_of(table.name), reg.owner_of(fk.column.table.name)
            if a != b:
                crossing.append(f"{table.name} -> {fk.column.table.name} ({a} -> {b})")
    assert not crossing, f"cross-database foreign keys in models: {crossing}"


# ---- include_object -------------------------------------------------------------------------------------------------
class _Tbl:
    def __init__(self, name):
        self.name = name


class _Idx:
    def __init__(self, table):
        self.table = _Tbl(table)


def test_include_object_platform_side():
    f = make_include_object("platform")
    assert f(None, "platform_tenants", "table", False, None) is True
    assert f(None, "loads", "table", False, None) is False  # Tenant table never proposed on the Platform side
    assert f(None, "plans", "table", True, None) is False  # protected orphan never auto-altered/dropped
    assert f(None, "alembic_version", "table", True, None) is False
    assert f(_Idx("loads"), "ix_loads_x", "index", False, None) is False
    assert f(_Idx("platform_users"), "ix_pu", "index", False, None) is True


def test_include_object_tenant_side():
    f = make_include_object("tenant")
    assert f(None, "loads", "table", False, None) is True
    assert f(None, "platform_tenants", "table", False, None) is False
    assert f(None, "tenant_integration_secrets", "table", False, None) is False
    assert f(_Idx("platform_gmail_mailbox_index"), "ix", "index", False, None) is False
    assert f(_Idx("people"), "ix", "index", False, None) is True


@pytest.mark.parametrize("side", ["platform", "tenant"])
def test_include_object_refuses_unclassified_table(side):
    with pytest.raises(MigrationBoundaryError):
        make_include_object(side)(None, "brand_new_table", "table", False, None)


def test_env_files_use_the_filter():
    for track, side in (("alembic_platform", "platform"), ("alembic_tenant", "tenant")):
        src = (ROOT / track / "env.py").read_text()
        assert f'make_include_object("{side}")' in src
        assert src.count("include_object=_include_object") == 2  # offline and online


# ---- static analysis of real migrations -----------------------------------------------------------------------------
def test_all_existing_migrations_respect_the_boundary_and_baseline():
    assert problems(ROOT) == []


def test_platform_track_is_fully_analyzable_no_exemptions():
    _, unanalyzed = scan_repo(ROOT)
    assert [k for k, v in unanalyzed.items() if v["side"] == "platform"] == []


@pytest.mark.parametrize(
    "rev,table",
    [
        ("b9a8c7d6e5f4_broker_platform_global_link", "brokers"),
        ("a5b6c7d8e9f0_add_people_platform_user_id", "people"),
    ],
)
def test_named_tenant_migrations_touch_only_their_own_tenant_table(rev, table):
    """These two names contain 'platform' but only add a logical-id column to a tenant table (no FK, no platform table)."""
    a = analyze_revision_file(ROOT / "alembic_tenant" / "versions" / f"{rev}.py")
    assert set(a.tables) == {table}
    assert a.fk_targets == {}
    assert check_analysis(a, "tenant") == []
    assert unanalyzable_findings(a) == []
    print(f"BOUNDARY {rev}: tables={sorted(a.tables)} fk={sorted(a.fk_targets)} -> PASS")


# ---- deliberately wrong migrations are rejected ---------------------------------------------------------------------
def _analyze(tmp_path, body: str):
    p = tmp_path / "rev.py"
    p.write_text(textwrap.dedent(body))
    return analyze_revision_file(p)


def test_platform_migration_creating_a_tenant_table_is_rejected(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        import sqlalchemy as sa
        def upgrade():
            op.create_table("loads", sa.Column("id", sa.Integer(), primary_key=True))
    """)
    msgs = check_analysis(a, "platform")
    assert msgs and "Tenant table 'loads'" in msgs[0]


def test_tenant_migration_touching_a_platform_table_is_rejected(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        import sqlalchemy as sa
        def upgrade():
            op.add_column("platform_tenants", sa.Column("x", sa.Integer()))
    """)
    assert "Platform table 'platform_tenants'" in check_analysis(a, "tenant")[0]


def test_unclassified_table_is_rejected(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        import sqlalchemy as sa
        def upgrade():
            op.create_table("shiny_new_thing", sa.Column("id", sa.Integer(), primary_key=True))
    """)
    assert "unclassified" in check_analysis(a, "tenant")[0]
    assert "unclassified" in check_analysis(a, "platform")[0]


def test_cross_database_foreign_key_is_rejected(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        import sqlalchemy as sa
        def upgrade():
            op.create_table("people_extra", sa.Column("t", sa.Integer(), sa.ForeignKey("platform_tenants.id")))
    """)
    # people_extra is unclassified AND the FK crosses: both reported
    joined = " | ".join(check_analysis(a, "tenant"))
    assert "foreign key to 'platform_tenants' crosses into the Platform database" in joined


def test_batch_alter_and_raw_sql_are_followed(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        import sqlalchemy as sa
        def upgrade():
            with op.batch_alter_table("loads") as batch:
                batch.add_column(sa.Column("x", sa.Integer()))
            op.execute("UPDATE platform_users SET email = email")
    """)
    joined = " | ".join(check_analysis(a, "tenant"))
    assert "platform_users" in joined and "loads" not in joined


def test_unanalyzable_operations_are_reported_not_passed(tmp_path):
    a = _analyze(tmp_path, """
        from alembic import op
        def upgrade():
            t = "loads"
            for name in ("a", "b"):
                op.drop_table(name)
            op.execute(f"ALTER TABLE {t} ADD COLUMN z int")
            op.execute("CREATE FUNCTION f() RETURNS int AS $$ select 1 $$ LANGUAGE sql")
            op.some_new_operation("loads")
    """)
    found = unanalyzable_findings(a)
    assert len(found) == 4, found


def test_changed_pinned_file_or_new_unreviewed_file_fails_the_check(tmp_path):
    import json
    import shutil

    for d in ("alembic_platform/versions", "alembic_tenant/versions", "alembic/versions", "tests/data"):
        shutil.copytree(ROOT / d, tmp_path / d)
    for p in (ROOT / "alembic_tenant").glob("*.py"):
        shutil.copy(p, tmp_path / "alembic_tenant" / p.name)
    assert problems(tmp_path) == []
    new = tmp_path / "alembic_tenant" / "versions" / "zz_new.py"
    new.write_text('from alembic import op\n\ndef upgrade():\n    op.execute(f"ALTER TABLE {name} ADD COLUMN a int")\n')
    assert any("zz_new.py" in m and "not in the reviewed baseline" in m for m in problems(tmp_path))
    new.unlink()
    legacy = next((tmp_path / "alembic" / "versions").glob("*.py"))
    legacy.write_text(legacy.read_text() + "\n# edited\n")
    assert any("legacy tree is frozen" in m for m in problems(tmp_path))
    data = json.loads((tmp_path / "tests/data/migration_boundary_baseline.json").read_text())
    assert data["unanalyzable_reviewed"]


# ---- legacy alembic/ cannot be run by accident ----------------------------------------------------------------------
def test_legacy_alembic_refuses_to_run_without_explicit_override():
    for cmd in ("current", "upgrade head"):
        proc = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "alembic.ini", *cmd.split()],
            cwd=ROOT, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": "/tmp", "PYTHONPATH": str(ROOT)},
        )
        assert proc.returncode != 0
        assert "REFUSED: alembic/ is the legacy migration tree" in (proc.stderr + proc.stdout)
