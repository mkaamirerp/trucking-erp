"""Tenant revision graph: EQ01 split heads and historical POD/ln01 safeguards."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from scripts.tenant_revision_plan import (
    DW1C,
    DW1D,
    FMP02,
    EQ01_FMP,
    EQ01_X5,
    F02_FMP,
    F02_X5,
    LN01_FMP,
    LN01_X5,
    POD_DW1,
    POD_X5,
    X5,
    RevisionPlanError,
    ancestor_revisions,
    assert_target_matches_history,
    fuel_test_migrate_target,
    migration_target_for_request,
    pod_dw1_direct_parent,
    upgrade_plan,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def script() -> ScriptDirectory:
    cfg = Config(str(ROOT / "alembic_tenant.ini"))
    return ScriptDirectory.from_config(cfg)


def _heads(script: ScriptDirectory) -> set[str]:
    return set(script.get_heads())


def test_approved_heads_are_exactly_the_f02_pair_on_top_of_eq01(script: ScriptDirectory) -> None:
    assert _heads(script) == {F02_FMP, F02_X5}
    assert script.get_revision(F02_FMP).down_revision == EQ01_FMP
    assert script.get_revision(F02_X5).down_revision == EQ01_X5


def test_new_tenant_provisioning_stops_at_pod_x5(script: ScriptDirectory) -> None:
    from app.core.config import Settings

    assert Settings.model_fields["tenant_alembic_target_rev"].default == POD_X5
    ancestors = ancestor_revisions(script, POD_X5)
    assert EQ01_FMP not in ancestors
    assert EQ01_X5 not in ancestors


def test_x5_plan_creates_pod_once_without_dw1(script: ScriptDirectory) -> None:
    plan = assert_target_matches_history(script, X5, POD_X5)
    assert plan == [POD_X5]
    assert POD_DW1 not in plan
    assert DW1C not in plan


def test_empty_database_x5_target_does_not_include_dw1_pod(script: ScriptDirectory) -> None:
    plan = upgrade_plan(script, None, POD_X5)
    assert POD_X5 in plan
    assert POD_DW1 not in plan
    assert DW1C not in plan
    assert plan.count(POD_X5) == 1


def test_dw1d_plan_creates_pod_once_without_x5_revision(script: ScriptDirectory) -> None:
    assert pod_dw1_direct_parent(script) == DW1D
    plan = assert_target_matches_history(script, DW1D, POD_DW1)
    assert plan == [POD_DW1]
    assert POD_X5 not in plan


def test_dw1c_plan_steps_through_dw1d_to_pod(script: ScriptDirectory) -> None:
    plan = assert_target_matches_history(script, DW1C, POD_DW1)
    assert plan == [DW1D, POD_DW1]
    assert POD_X5 not in plan


def test_existing_i14_refuses_second_pod_revision(script: ScriptDirectory) -> None:
    with pytest.raises(RevisionPlanError, match="already at"):
        assert_target_matches_history(script, POD_DW1, POD_X5)
    with pytest.raises(RevisionPlanError, match="already at"):
        assert_target_matches_history(script, POD_X5, POD_DW1)


def test_upgrade_heads_from_x5_would_run_both_ln01_revisions(script: ScriptDirectory) -> None:
    """`upgrade heads` from x5 reaches both branches. That plan is forbidden."""
    pending: set[str] = set()
    for head in script.get_heads():
        pending.update(upgrade_plan(script, X5, head))
    assert LN01_X5 in pending
    assert LN01_FMP in pending
    with pytest.raises(Exception, match="multiple heads"):
        script.get_current_head()


def test_explicit_tenant_targets_stay_usable_and_head_fails_closed(script: ScriptDirectory) -> None:
    assert migration_target_for_request(script, LN01_FMP, EQ01_FMP) == EQ01_FMP
    assert migration_target_for_request(script, LN01_X5, EQ01_X5) == EQ01_X5
    assert migration_target_for_request(script, EQ01_FMP, EQ01_FMP) == EQ01_FMP
    assert migration_target_for_request(script, EQ01_X5, EQ01_X5) == EQ01_X5

    # Historical lineage pinning still works in the direct revision planner.
    assert assert_target_matches_history(script, POD_X5, LN01_X5) == [LN01_X5]
    assert assert_target_matches_history(script, FMP02, LN01_FMP) == [LN01_FMP]

    with pytest.raises(RevisionPlanError, match="refusing upgrade head"):
        migration_target_for_request(script, X5, "head")
    with pytest.raises(RevisionPlanError, match="refusing upgrade head"):
        migration_target_for_request(script, None, None)
    with pytest.raises(RevisionPlanError, match="already at"):
        migration_target_for_request(script, EQ01_FMP, EQ01_X5)
    with pytest.raises(RevisionPlanError, match="must be one of"):
        migration_target_for_request(script, X5, "dw1c_composite_fk_set_null_optional_columns")


def test_fuel_migrate_picks_one_branch_and_rejects_the_other(script: ScriptDirectory) -> None:
    assert fuel_test_migrate_target(script, X5) == F02_X5
    assert fuel_test_migrate_target(script, None) == F02_X5
    assert fuel_test_migrate_target(script, DW1D) == POD_DW1
    assert fuel_test_migrate_target(script, DW1C) == POD_DW1
    assert fuel_test_migrate_target(script, POD_DW1) == POD_DW1
    assert fuel_test_migrate_target(script, POD_X5) == F02_X5
    assert fuel_test_migrate_target(script, LN01_X5) == F02_X5
    assert fuel_test_migrate_target(script, LN01_FMP) == F02_FMP
    assert fuel_test_migrate_target(script, FMP02) == F02_FMP
    assert fuel_test_migrate_target(script, EQ01_X5) == F02_X5
    assert fuel_test_migrate_target(script, EQ01_FMP) == F02_FMP

    x5_plan = upgrade_plan(script, X5, fuel_test_migrate_target(script, X5))
    dw1_plan = upgrade_plan(script, DW1D, fuel_test_migrate_target(script, DW1D))
    dw1c_plan = upgrade_plan(script, DW1C, fuel_test_migrate_target(script, DW1C))
    fmp_plan = upgrade_plan(script, FMP02, fuel_test_migrate_target(script, FMP02))
    assert x5_plan[-1] == F02_X5
    assert POD_X5 in x5_plan and LN01_X5 in x5_plan and EQ01_X5 in x5_plan
    assert dw1_plan == [POD_DW1]
    assert dw1c_plan == [DW1D, POD_DW1]
    assert fmp_plan == [LN01_FMP, EQ01_FMP, F02_FMP]
    assert POD_DW1 not in x5_plan and EQ01_FMP not in x5_plan
    assert POD_X5 not in dw1_plan
    with pytest.raises(RevisionPlanError):
        fuel_test_migrate_target(script, "not-a-real-revision")
