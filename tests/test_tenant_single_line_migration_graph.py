"""Tenant Alembic graph is one line with one head; revision planner and pin agree with it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from scripts.tenant_revision_plan import (
    RevisionPlanError,
    ancestor_revisions,
    assert_target_matches_history,
    fuel_test_migrate_target,
    migration_target_for_request,
    upgrade_plan,
)

ROOT = Path(__file__).resolve().parents[1]
PIN = "td01_drop_unused_role_tables"  # the head (pin) since 2026-11-21
F03 = "f03_custody_event_corrections_x5"  # the head when the catch-up plan below was written
PREVIOUS_PIN = "tenant_users_person_link_x5"


@pytest.fixture(scope="module")
def script() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(ROOT / "alembic_tenant.ini")))


def test_exactly_one_head_and_it_is_the_pin(script: ScriptDirectory) -> None:
    assert script.get_heads() == [PIN]


def test_settings_pin_is_the_head() -> None:
    from app.core.config import Settings

    assert Settings.model_fields["tenant_alembic_target_rev"].default == PIN


def test_no_fmp_line_revisions_remain(script: ScriptDirectory) -> None:
    ids = [rev.revision for rev in script.walk_revisions()]
    assert not [r for r in ids if r.endswith("_fmp")]
    assert not (ROOT / "alembic_tenant" / "versions" / "tenant_users_person_link_fmp.py").exists()


def test_previous_pin_is_an_ancestor_and_catch_up_plan_is_the_eight_siblings(script: ScriptDirectory) -> None:
    assert PREVIOUS_PIN in ancestor_revisions(script, F03)
    assert assert_target_matches_history(script, PREVIOUS_PIN, F03) == [
        "dw0_merge_tenant_heads_noop_x5",
        "dw1_load_workspace_draft_foundation_x5",
        "dw1b_tenant_scope_dw1_foreign_keys_x5",
        "dw1c_composite_fk_set_null_optional_columns_x5",
        "dw1d_load_commercial_evidence_retention_varchar32_x5",
        "fmp01_future_movement_plan_x5",
        "fmp02_fmp_tenant_scope_x5",
        F03,
    ]


def test_empty_database_plan_runs_each_revision_once_and_ends_at_pin(script: ScriptDirectory) -> None:
    plan = upgrade_plan(script, None, "head")
    assert plan[-1] == PIN
    assert len(plan) == len(set(plan))
    assert len(plan) == len(list(script.walk_revisions()))


def test_head_request_resolves_and_explicit_target_is_validated(script: ScriptDirectory) -> None:
    assert migration_target_for_request(script, None, None) == "head"
    assert migration_target_for_request(script, PREVIOUS_PIN, "head") == "head"
    assert migration_target_for_request(script, PREVIOUS_PIN, PIN) == PIN
    assert migration_target_for_request(script, PIN, PIN) == PIN


def test_same_revision_is_a_noop_plan(script: ScriptDirectory) -> None:
    assert assert_target_matches_history(script, PIN, PIN) == []


def test_target_behind_database_or_unknown_is_refused(script: ScriptDirectory) -> None:
    with pytest.raises(RevisionPlanError, match="not ahead"):
        assert_target_matches_history(script, PIN, PREVIOUS_PIN)
    with pytest.raises(RevisionPlanError, match="unknown revision"):
        assert_target_matches_history(script, PREVIOUS_PIN, "people_user_id_fmp")
    with pytest.raises(RevisionPlanError, match="unknown revision"):
        assert_target_matches_history(script, "dw1d_load_commercial_evidence_retention_varchar32", PIN)


def test_fuel_test_target_is_the_single_head(script: ScriptDirectory) -> None:
    assert fuel_test_migrate_target(script, None) == PIN
    assert fuel_test_migrate_target(script, PREVIOUS_PIN) == PIN
    assert fuel_test_migrate_target(script, PIN) == PIN


def test_demo_clone_default_revision_is_the_pin(script: ScriptDirectory) -> None:
    from scripts.demo_clone_runner import DEFAULT_DEMO_CLONE_TENANT_REVISION

    assert DEFAULT_DEMO_CLONE_TENANT_REVISION == PIN
    assert DEFAULT_DEMO_CLONE_TENANT_REVISION in {rev.revision for rev in script.walk_revisions()}


def test_pc01_is_the_head_and_is_rebased_on_the_previous_head(script: ScriptDirectory) -> None:
    """pc01 (payees, compensation_profiles) was re-parented on pp01a when activated; moving it unchanged would fork."""
    text = (ROOT / "alembic_tenant" / "versions" / "pc01_payee_compensation.py").read_text()
    assert re.search(r'^down_revision = "pp01a_retire_drivers_table"$', text, re.M)
    assert script.get_revision("pc01_payee_compensation").down_revision == "pp01a_retire_drivers_table"
    assert script.get_revision(PIN).down_revision == "pc01_payee_compensation"
    assert "pc01_payee_compensation" in {rev.revision for rev in script.walk_revisions()}
    assert not (ROOT / "alembic_tenant" / "pending").exists()
