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
    unanalyzable_findings,
)
from tools.check_migration_boundary import problems

ROOT = Path(__file__).resolve().parents[1]


# ---- registry -------------------------------------------------------------------------------------------------------
def test_registry_has_no_overlap_and_expected_counts():
    assert not (reg.PLATFORM_HISTORY & reg.TENANT_HISTORY)
    assert len(reg.PLATFORM_ACTIVE) == 39  # + platform_tax_form_templates (pf02), signup_attempt_revocations (pf03), 4 billing tables (pf05), 5 manual-billing tables (pf07)
    assert len(reg.PLATFORM_PROTECTED) == 7
    assert len(reg.PLATFORM_TABLES) == 46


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
    assert f(_Idx("platform_users"), "ix_pu", "index", False, None) is False  # indexes are authored in migrations, not compared
    assert f(_Idx("platform_users"), "email", "column", False, None) is True  # columns are compared
    assert f(_Idx("loads"), "x", "column", False, None) is False


def test_include_object_tenant_side():
    f = make_include_object("tenant")
    assert f(None, "loads", "table", False, None) is True
    assert f(None, "platform_tenants", "table", False, None) is False
    assert f(None, "tenant_integration_secrets", "table", False, None) is False
    assert f(_Idx("platform_gmail_mailbox_index"), "ix", "index", False, None) is False
    assert f(_Idx("people"), "ix", "index", False, None) is False
    assert f(_Idx("people"), "first_name", "column", False, None) is True
    assert f(None, "rbac_policies", "table", True, None) is False  # reflected, no model (hand-written SQL): never dropped


def test_include_object_never_creates_models_awaiting_approval_or_compares_models_ahead_of_the_db(monkeypatch):
    import app.db.migration_boundary as mb

    monkeypatch.setattr(mb, "TENANT_AWAITING_APPROVAL", frozenset({"loads"}))
    monkeypatch.setattr(mb, "TENANT_MODEL_AHEAD_PENDING_DESIGN", frozenset({"trips"}))
    f = make_include_object("tenant")
    assert f(None, "loads", "table", False, None) is False  # a model in code is not an approved table
    assert f(_Idx("loads"), "x", "column", False, None) is False
    assert f(None, "trips", "table", False, None) is False  # model ahead of the DB for a redesign: not compared
    assert f(None, "people", "table", False, None) is True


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


def test_both_tracks_are_fully_analyzable_no_exemptions():
    from app.db.migration_boundary import scan_repo

    assert scan_repo(ROOT) == []  # boundary, analyzability and no application-code imports, for both tracks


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
            op.execute("DO $$ BEGIN PERFORM 1; END $$")
            op.some_new_operation("loads")
    """)
    found = unanalyzable_findings(a)
    assert len(found) == 4, found  # dynamic drop_table, f-string SQL, DO block, unknown operation


def _copy_tree(tmp_path):
    import shutil

    for d in ("alembic_platform/versions", "alembic_tenant/versions"):
        shutil.copytree(ROOT / d, tmp_path / d)


def test_unanalyzable_new_file_import_of_app_code_and_a_returning_legacy_tree_fail_the_check(tmp_path):
    _copy_tree(tmp_path)
    assert problems(tmp_path) == []
    bad = tmp_path / "alembic_tenant" / "versions" / "zz_new.py"
    bad.write_text('from alembic import op\n\ndef upgrade():\n    op.execute(f"ALTER TABLE {name} ADD COLUMN a int")\n')
    assert any("zz_new.py" in m and "cannot be analyzed" not in m and "f-string" in m for m in problems(tmp_path))
    bad.write_text("from app.services.trip_mirror_catchup import SQL_X\n\ndef upgrade():\n    pass\n")
    assert any("imports application code" in m for m in problems(tmp_path))
    bad.unlink()
    (tmp_path / "alembic.ini").write_text("[alembic]\n")
    assert any("alembic.ini: must not exist" in m for m in problems(tmp_path))


def test_function_and_trigger_sql_is_analyzed_but_do_blocks_are_rejected(tmp_path):
    ok = _analyze(tmp_path, """
        from alembic import op
        def upgrade():
            op.execute(\"\"\"
            CREATE FUNCTION f() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END; $$;
            \"\"\")
            op.execute("CREATE TRIGGER t BEFORE UPDATE ON people FOR EACH ROW EXECUTE PROCEDURE f()")
    """)
    assert unanalyzable_findings(ok) == [] and set(ok.tables) == {"people"}
    ct = _analyze(tmp_path, """
        from alembic import op
        def upgrade():
            op.execute("CREATE CONSTRAINT TRIGGER t AFTER INSERT OR UPDATE ON people DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION f()")
            op.execute("CREATE CONSTRAINT TRIGGER t2 AFTER UPDATE ON platform_tenants DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION f()")
    """)
    assert unanalyzable_findings(ct) == [] and set(ct.tables) == {"people", "platform_tenants"}
    bad = _analyze(tmp_path, """
        from alembic import op
        def upgrade():
            op.execute("DO $$ BEGIN PERFORM 1; END $$")
    """)
    assert len(unanalyzable_findings(bad)) == 1
    cross = _analyze(tmp_path, """
        from alembic import op
        def upgrade():
            op.execute("CREATE TRIGGER t BEFORE UPDATE ON platform_tenants FOR EACH ROW EXECUTE PROCEDURE f()")
    """)
    assert "Platform table 'platform_tenants'" in check_analysis(cross, "tenant")[0]


def test_platform_line_is_one_baseline_root_and_no_legacy_tree_exists():
    assert sorted(p.name for p in (ROOT / "alembic_platform/versions").glob("*.py")) == ["pf01_offer_validity_days.py", "pf02_tax_form_templates.py", "pf03_signup_attempt_revocations.py", "pf04_sub_package_trial_start.py", "pf05_billing_catalogue_grants.py", "pf06_admin_session_version.py", "pf07_manual_billing.py", "platform_baseline_0050.py"]
    assert sorted(p.name for p in (ROOT / "alembic_tenant/versions").glob("*.py")) == ["tenant_baseline.py"]
    for stray in ("alembic.ini", "alembic/versions", "alembic_platform/history"):
        assert not (ROOT / stray).exists(), stray


# ---- a bare `alembic` command has nothing to run -----------------------------------------------------------------------
def test_bare_alembic_command_cannot_run_anything():
    """No root alembic.ini: a bare `alembic upgrade head` fails instead of touching a migration tree."""
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": "/tmp", "PYTHONPATH": str(ROOT)},
    )
    assert proc.returncode != 0
