"""RBAC policy resolver (Step 1): union, limits, admin bypass."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.authz.access_policies.matrix_items import MATRIX_ITEMS
from app.authz.access_policies.resolver import (
    MemberPolicySnapshot,
    PolicyCells,
    apply_limits,
    member_ref_from_current_user,
    merge_policy_cells,
    resolve_access,
)
from app.authz.registry import ADMIN_ROLES


def _cells(**values: str) -> PolicyCells:
    return PolicyCells(values=dict(values))


def test_member_ref_platform_uses_platform_tenant_member_id() -> None:
    user = SimpleNamespace(
        tenant=SimpleNamespace(tenant_auth_mode="platform"),
        member_id=42,
        tenant_local_member_id=None,
        tenant_user=None,
    )
    ref = member_ref_from_current_user(user)
    assert ref is not None
    assert ref.source == "platform"
    assert ref.member_id == 42


def test_member_ref_tenant_local_uses_workspace_member_id() -> None:
    user = SimpleNamespace(
        tenant=SimpleNamespace(tenant_auth_mode="tenant"),
        member_id=99,
        tenant_local_member_id=7,
        tenant_user=object(),
    )
    ref = member_ref_from_current_user(user)
    assert ref is not None
    assert ref.source == "tenant"
    assert ref.member_id == 7


def test_merge_policies_takes_highest_level_per_item() -> None:
    left = _cells(l_stops="View", l_create="On")
    right = _cells(l_stops="Edit", l_create="Off")
    merged = merge_policy_cells((left, right))
    assert merged["l_stops"] == "Edit"
    assert merged["l_create"] == "On"


def test_limits_win_over_policy_union() -> None:
    merged = merge_policy_cells((_cells(l_rates="Edit"),))
    capped, flags = apply_limits(merged, {"l_rates": "View"})
    assert capped["l_rates"] == "View"
    assert flags["l_rates"] is True


@pytest.mark.parametrize("role", sorted(ADMIN_ROLES))
def test_admin_roles_ignore_limits_and_gain_admin_only_pairs(role: str) -> None:
    snapshot = MemberPolicySnapshot(
        membership_role=role,
        policies=(_cells(l_stops="None"),),
        limits={"l_stops": "None", "l_rates": "View"},
    )
    resolved = resolve_access(snapshot)
    assert resolved.items["l_stops"].value == "Edit"
    assert ("tenant.admin", "access") in resolved.capability_pairs
    assert ("payroll.periods", "open_close") in resolved.capability_pairs


def test_dispatcher_like_policy_resolves_expected_pairs() -> None:
    snapshot = MemberPolicySnapshot(
        membership_role="TENANT_MEMBER",
        policies=(
            _cells(
                l_stops="Edit",
                l_rates="View",
                l_create="On",
                d_board="Edit",
                d_fleet="View",
                d_equip="On",
                t_plan="Edit",
                t_assign="On",
                p_names="View",
            ),
        ),
        limits={},
    )
    pairs = resolve_access(snapshot).capability_pairs
    assert ("loads.records", "update") in pairs
    assert ("loads.records", "view") in pairs
    assert ("loads.records", "create") in pairs
    assert ("dispatch.board", "view") in pairs
    assert ("assets.trucks", "manage") in pairs
    assert ("trips.assignment", "manage") in pairs
    assert ("people.driver_roster", "view") in pairs
    assert ("tenant.admin", "access") not in pairs


def test_personal_limit_can_downgrade_edit_to_view() -> None:
    snapshot = MemberPolicySnapshot(
        membership_role="TENANT_MEMBER",
        policies=(_cells(l_rates="Edit"),),
        limits={"l_rates": "View"},
    )
    resolved = resolve_access(snapshot)
    assert resolved.items["l_rates"].value == "View"
    assert resolved.items["l_rates"].capped is True
    assert ("loads.records", "update") not in resolved.capability_pairs
    assert ("loads.records", "view") in resolved.capability_pairs


def test_locked_delete_item_never_appears_in_resolved_items() -> None:
    snapshot = MemberPolicySnapshot(
        membership_role="TENANT_MEMBER",
        policies=(_cells(l_stops="Edit"),),
        limits={},
    )
    resolved = resolve_access(snapshot)
    assert "l_delete" not in resolved.items
    assert "l_delete" not in MATRIX_ITEMS or MATRIX_ITEMS["l_delete"].item_type == "X"
