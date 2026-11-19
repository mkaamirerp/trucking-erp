"""RBAC matrix item catalog must account for every Phase 1 capability."""

from __future__ import annotations

from app.authz.catalog import CAPABILITIES
from app.authz.access_policies.matrix_items import (
    ADMIN_ONLY_CAPABILITY_PAIRS,
    CATALOG,
    LOCKED_ITEM_IDS,
    MATRIX_ITEMS,
    pairs_reachable_from_matrix_items,
)


def test_matrix_has_thirty_three_items_in_mockup_order() -> None:
    expected_ids = [
        "l_stops",
        "l_rates",
        "l_broker",
        "l_notes",
        "l_create",
        "l_ready",
        "l_parse",
        "l_customs",
        "l_cancel",
        "l_delete",
        "d_board",
        "d_fleet",
        "d_equip",
        "t_plan",
        "t_assign",
        "t_sched",
        "t_exec",
        "t_cust",
        "t_cancel",
        "y_runs",
        "y_comp",
        "y_mile",
        "f_fuel",
        "f_setup",
        "f_tolls",
        "f_tollimp",
        "p_names",
        "p_docs",
        "p_prof",
        "a_users",
        "a_roles",
        "a_set",
        "a_audit",
    ]
    assert [item.id for item in CATALOG] == expected_ids
    assert len(MATRIX_ITEMS) == 33


def test_delete_load_item_is_locked_and_not_grantable() -> None:
    item = MATRIX_ITEMS["l_delete"]
    assert item.item_type == "X"
    assert "l_delete" in LOCKED_ITEM_IDS
    assert item.pairs_for_value("None") == frozenset()


def test_every_catalog_capability_is_mapped_or_admin_only() -> None:
    catalog = frozenset(CAPABILITIES)
    mapped = pairs_reachable_from_matrix_items()
    assert mapped <= catalog
    assert ADMIN_ONLY_CAPABILITY_PAIRS <= catalog
    assert mapped.isdisjoint(ADMIN_ONLY_CAPABILITY_PAIRS)
    unaccounted = catalog - mapped - ADMIN_ONLY_CAPABILITY_PAIRS
    assert not unaccounted, f"unaccounted capabilities: {sorted(unaccounted)}"
    extra = mapped - catalog
    assert not extra, f"matrix references unknown capabilities: {sorted(extra)}"


def test_admin_only_list_is_documented_tenant_and_payroll_gates() -> None:
    assert ADMIN_ONLY_CAPABILITY_PAIRS == frozenset(
        {
            ("tenant.admin", "access"),
            ("tenant.full_access", "access"),
            ("payroll.periods", "open_close"),
        }
    )
