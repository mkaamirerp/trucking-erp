"""Idempotent starter RBAC policies from docs/mockups/roles_matrix_v1.html (not auto-run)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.matrix_items import MATRIX_ITEMS, CellValue, default_cell_value
from app.models.rbac_policy import RbacPolicy, RbacPolicyCell

PolicyKind = Literal["system", "custom"]

# Mockup: var ADMINDEFAULT / var SENSITIVE
_ADMIN_DEFAULT_SWITCHES = frozenset({"l_cancel", "t_cancel", "f_setup"})
_SENSITIVE_ITEMS = frozenset(
    {
        "y_runs",
        "y_comp",
        "y_mile",
        "f_setup",
        "p_docs",
        "p_prof",
        "a_users",
        "a_roles",
        "a_set",
        "a_audit",
    }
)

_DISPATCHER_CELLS: dict[str, CellValue] = {
    "l_stops": "Edit",
    "l_rates": "View",
    "l_broker": "Edit",
    "l_notes": "Edit",
    "l_create": "On",
    "l_ready": "On",
    "l_parse": "On",
    "d_board": "Edit",
    "d_fleet": "View",
    "d_equip": "On",
    "t_plan": "Edit",
    "t_assign": "On",
    "t_sched": "On",
    "t_exec": "On",
    "t_cust": "On",
    "f_tolls": "View",
    "p_names": "View",
}


def _all_cells(fn) -> dict[str, CellValue]:
    out: dict[str, CellValue] = {}
    for item in MATRIX_ITEMS.values():
        if item.item_type == "X":
            continue
        out[item.id] = fn(item)
    return out


def _cells_with_overrides(overrides: dict[str, CellValue]) -> dict[str, CellValue]:
    return _all_cells(lambda it: overrides.get(it.id, default_cell_value(it)))


def _admin_policy_cells() -> dict[str, CellValue]:
    return _all_cells(lambda it: "Edit" if it.item_type == "L" else "On")


def _full_access_policy_cells() -> dict[str, CellValue]:
    def value(item):
        if item.area == "Admin" or item.id in _ADMIN_DEFAULT_SWITCHES:
            return default_cell_value(item)
        return "Edit" if item.item_type == "L" else "On"

    return _all_cells(value)


def _read_only_policy_cells() -> dict[str, CellValue]:
    def value(item):
        if item.item_type == "S" or item.id in _SENSITIVE_ITEMS:
            return default_cell_value(item)
        return "View"

    return _all_cells(value)


@dataclass(frozen=True)
class StarterPolicySpec:
    name: str
    kind: PolicyKind
    cells: dict[str, CellValue]
    locked: bool = False


STARTER_POLICY_SPECS: tuple[StarterPolicySpec, ...] = (
    StarterPolicySpec("Admin", "system", _admin_policy_cells(), locked=True),
    StarterPolicySpec("Full access", "system", _full_access_policy_cells(), locked=True),
    StarterPolicySpec("Dispatcher", "custom", _cells_with_overrides(_DISPATCHER_CELLS)),
    StarterPolicySpec("Read only", "system", _read_only_policy_cells(), locked=True),
    StarterPolicySpec("Fuel – View", "system", _cells_with_overrides({"f_fuel": "View"}), locked=True),
    StarterPolicySpec(
        "Fuel – Read & Write",
        "system",
        _cells_with_overrides({"f_fuel": "Edit"}),
        locked=True,
    ),
    StarterPolicySpec(
        "Mileage & Hours",
        "system",
        _cells_with_overrides({"y_mile": "Edit"}),
        locked=True,
    ),
    StarterPolicySpec(
        "Payroll – View only",
        "system",
        _cells_with_overrides({"y_runs": "View"}),
        locked=True,
    ),
)

SYSTEM_ADMIN_POLICY_NAME = "Admin"


def starter_policy_names() -> frozenset[str]:
    return frozenset(spec.name for spec in STARTER_POLICY_SPECS)


def seed_system_policies(session: Session, tenant_id: int) -> dict[str, int]:
    """Create missing starter policies. Idempotent; never mutates existing rows."""
    name_to_id: dict[str, int] = {}
    for spec in STARTER_POLICY_SPECS:
        existing = session.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.name == spec.name,
            )
        )
        if existing is not None:
            name_to_id[spec.name] = int(existing.id)
            continue
        policy = RbacPolicy(
            tenant_id=tenant_id,
            name=spec.name,
            description=None,
            kind=spec.kind,
            created_by_member_source=None,
            created_by_member_id=None,
        )
        session.add(policy)
        session.flush()
        for item_id, value in spec.cells.items():
            session.add(
                RbacPolicyCell(policy_id=policy.id, item_id=item_id, value=value)
            )
        name_to_id[spec.name] = int(policy.id)
    return name_to_id


def policy_cells_for_name(session: Session, tenant_id: int, policy_name: str) -> dict[str, CellValue]:
    policy = session.scalar(
        select(RbacPolicy).where(
            RbacPolicy.tenant_id == tenant_id,
            RbacPolicy.name == policy_name,
        )
    )
    if policy is None:
        raise LookupError(f"policy not found: {policy_name!r}")
    rows = session.scalars(
        select(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy.id)
    ).all()
    return {row.item_id: row.value for row in rows}  # type: ignore[misc]
