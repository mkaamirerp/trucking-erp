"""RBAC Step 1b: migration proof, seed, resolver integration on disposable DB."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import func, select

from app.authz.policy_resolver import resolve_access
from app.authz.rbac_load import snapshot_from_policy_names
from app.authz.rbac_seed import policy_cells_for_name, seed_system_policies
from app.authz.rbac_starter_specs import STARTER_POLICY_SPECS, starter_policy_names
from app.models.rbac_policy import RbacPolicy, RbacPolicyCell
from tests.support.rbac_disposable import (
    disposable_tenant_db,
    postgres_admin_url,
    prove_rbac_migration_lineage,
)


@pytest.fixture(scope="module")
def _require_playground():
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    from app.core.integration_db_guard import dev_playground_enabled

    if not dev_playground_enabled():
        pytest.fail("TRUCKERP_DEV_PLAYGROUND=1 is required for RBAC disposable DB tests")


def test_rbac_migration_fmp_lineage_proves_upgrade_downgrade(_require_playground, postgres_admin_url: str) -> None:
    prove_rbac_migration_lineage(
        postgres_admin_url,
        revision="rbac_policy_foundation_fmp",
        down_revision="dispatch_cp3_trip_movement_route_fmp",
    )


def test_rbac_migration_x5_lineage_proves_upgrade_downgrade(_require_playground, postgres_admin_url: str) -> None:
    prove_rbac_migration_lineage(
        postgres_admin_url,
        revision="rbac_policy_foundation_x5",
        down_revision="dispatch_cp3_trip_movement_route_x5",
    )


def test_seed_creates_eight_policies_matching_mockup(disposable_tenant_db) -> None:
    _sync_url, session_factory = disposable_tenant_db
    tenant_id = 17
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        count = session.scalar(
            select(func.count()).select_from(RbacPolicy).where(RbacPolicy.tenant_id == tenant_id)
        )
        assert count == 8
        names = set(
            session.scalars(
                select(RbacPolicy.name).where(RbacPolicy.tenant_id == tenant_id)
            ).all()
        )
        assert names == starter_policy_names()
        for spec in STARTER_POLICY_SPECS:
            stored = policy_cells_for_name(session, tenant_id, spec.name)
            assert stored == spec.cells


def test_seed_second_run_is_noop_and_preserves_edited_dispatcher(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        before_policies = session.scalars(
            select(RbacPolicy.id).where(RbacPolicy.tenant_id == tenant_id)
        ).all()
        dispatcher = session.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.name == "Dispatcher",
            )
        )
        assert dispatcher is not None
        cell = session.scalar(
            select(RbacPolicyCell).where(
                RbacPolicyCell.policy_id == dispatcher.id,
                RbacPolicyCell.item_id == "l_rates",
            )
        )
        assert cell is not None
        cell.value = "Edit"
        session.commit()
        edited = cell.value

        seed_system_policies(session, tenant_id)
        session.commit()

        after_policies = session.scalars(
            select(RbacPolicy.id).where(RbacPolicy.tenant_id == tenant_id)
        ).all()
        assert sorted(before_policies) == sorted(after_policies)
        cell_after = session.scalar(
            select(RbacPolicyCell).where(
                RbacPolicyCell.policy_id == dispatcher.id,
                RbacPolicyCell.item_id == "l_rates",
            )
        )
        assert cell_after is not None
        assert cell_after.value == edited


def test_resolve_dispatcher_from_seeded_rows(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        snapshot = snapshot_from_policy_names(session, tenant_id, ("Dispatcher",))
        pairs = resolve_access(snapshot).capability_pairs
        assert ("trips.assignment", "manage") in pairs
        assert ("trips.schedule", "manage") in pairs
        assert ("loads.records", "create") in pairs
        assert ("payroll.runs", "view") not in pairs
        assert ("people.compensation", "view") not in pairs
        assert ("tenant.users", "list") not in pairs


def test_dispatcher_plus_fuel_view_adds_fuel_read_only(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        snapshot = snapshot_from_policy_names(
            session, tenant_id, ("Dispatcher", "Fuel – View")
        )
        pairs = resolve_access(snapshot).capability_pairs
        assert ("fuel.review", "view") in pairs
        assert ("fuel.reconciliation", "view") in pairs
        assert ("fuel.review", "manage") not in pairs
        assert ("fuel.reconciliation", "run") not in pairs


def test_known_gap_rates_not_enforceable(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        snapshot = snapshot_from_policy_names(session, tenant_id, ("Dispatcher",))
        resolved = resolve_access(snapshot)
        assert resolved.items["l_rates"].value == "View"
        assert ("loads.records", "update") in resolved.capability_pairs


def test_known_gap_equipment_overlap(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        snapshot = snapshot_from_policy_names(session, tenant_id, ("Dispatcher",))
        resolved = resolve_access(snapshot)
        pairs = resolved.capability_pairs
        assert ("assets.trucks", "manage") in pairs
        assert resolved.items["d_fleet"].value == "View"
        assert resolved.items["d_equip"].value == "On"


def test_limit_on_one_item_does_not_strip_capability_from_another_item(disposable_tenant_db) -> None:
    tenant_id = 17
    _sync_url, session_factory = disposable_tenant_db
    with session_factory() as session:
        seed_system_policies(session, tenant_id)
        session.commit()
        snapshot = snapshot_from_policy_names(
            session,
            tenant_id,
            ("Dispatcher",),
            limits={"l_rates": "View"},
        )
        pairs = resolve_access(snapshot).capability_pairs
        assert ("loads.records", "update") in pairs
        assert resolve_access(snapshot).items["l_stops"].value == "Edit"
