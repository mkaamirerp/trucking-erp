"""Resolve matrix policies + limits into effective capability pairs (Step 1, no enforcement)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.authz.catalog import CAPABILITIES
from app.authz.matrix_items import (
    ADMIN_ONLY_CAPABILITY_PAIRS,
    LOCKED_ITEM_IDS,
    MATRIX_ITEMS,
    CellValue,
    MatrixItem,
    default_cell_value,
)
from app.authz.registry import ADMIN_ROLES
from app.deps.admin import is_tenant_admin

MemberSource = Literal["platform", "tenant"]


@dataclass(frozen=True)
class MemberRef:
    """Tenant member identity aligned with CurrentUser / S0 authz."""

    source: MemberSource
    member_id: int


@dataclass(frozen=True)
class PolicyCells:
    """item_id -> stored cell value for one policy."""

    values: dict[str, CellValue]


@dataclass(frozen=True)
class MemberPolicySnapshot:
    membership_role: str | None
    policies: tuple[PolicyCells, ...]
    limits: dict[str, CellValue]
    include_admin_only: bool = False


@dataclass(frozen=True)
class EffectiveItemAccess:
    value: CellValue
    capped: bool


@dataclass(frozen=True)
class ResolvedAccess:
    """Effective matrix cells and derived capability pairs for one member."""

    items: dict[str, EffectiveItemAccess]
    capability_pairs: frozenset[tuple[str, str]]


def member_ref_from_current_user(user: object) -> MemberRef | None:
    """Map authenticated CurrentUser to rbac_member_* identity."""
    from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth

    tenant = getattr(user, "tenant", None)
    if tenant is None:
        return None
    mode = getattr(tenant, "tenant_auth_mode", None) or "platform"
    if tenant_uses_tenant_db_auth(mode):
        local_id = getattr(user, "tenant_local_member_id", None)
        if local_id is None:
            return None
        return MemberRef("tenant", int(local_id))
    platform_id = getattr(user, "member_id", None)
    if platform_id is None:
        return None
    return MemberRef("platform", int(platform_id))


def membership_has_full_matrix_access(role: str | None) -> bool:
    """Owner/admin roles keep full access and ignore limits."""
    return is_tenant_admin(role)


def rank_item_value(item: MatrixItem, value: CellValue) -> int:
    if item.item_type == "L":
        return {"None": 0, "View": 1, "Edit": 2}[value]  # type: ignore[index]
    return 1 if value == "On" else 0


def normalize_policy_cell(item: MatrixItem, value: CellValue) -> CellValue:
    if item.item_type == "L":
        if value not in ("None", "View", "Edit"):
            raise ValueError(f"invalid level {value!r} for item {item.id}")
        return value
    if value not in ("Off", "On"):
        raise ValueError(f"invalid switch {value!r} for item {item.id}")
    return value


def normalize_limit(item: MatrixItem, cap: CellValue) -> CellValue:
    if item.item_type == "L":
        if cap not in ("None", "View", "Edit"):
            raise ValueError(f"invalid limit {cap!r} for level item {item.id}")
        return cap
    if cap != "Off":
        raise ValueError(f"switch item {item.id} limits must use Off, got {cap!r}")
    return "Off"


def merge_policy_cells(policies: tuple[PolicyCells, ...]) -> dict[str, CellValue]:
    """Union policies: highest level per matrix item."""
    merged: dict[str, CellValue] = {}
    for item in MATRIX_ITEMS.values():
        if item.item_type == "X":
            continue
        best = default_cell_value(item)
        for policy in policies:
            raw = policy.values.get(item.id)
            if raw is None:
                continue
            candidate = normalize_policy_cell(item, raw)
            if rank_item_value(item, candidate) > rank_item_value(item, best):
                best = candidate
        merged[item.id] = best
    return merged


def apply_limits(
    merged: dict[str, CellValue],
    limits: dict[str, CellValue],
) -> tuple[dict[str, CellValue], dict[str, bool]]:
    """Apply per-member limits. Limits always win when stricter."""
    out = dict(merged)
    capped: dict[str, bool] = {}
    for item_id, cap in limits.items():
        item = MATRIX_ITEMS.get(item_id)
        if item is None or item.item_type == "X":
            continue
        cap_norm = normalize_limit(item, cap)
        before = out.get(item_id, default_cell_value(item))
        if rank_item_value(item, cap_norm) < rank_item_value(item, before):
            out[item_id] = cap_norm
            capped[item_id] = True
        else:
            capped[item_id] = False
    return out, capped


def full_access_item_values() -> dict[str, CellValue]:
    values: dict[str, CellValue] = {}
    for item in MATRIX_ITEMS.values():
        if item.item_type == "X":
            continue
        values[item.id] = "Edit" if item.item_type == "L" else "On"
    return values


def resolve_access(snapshot: MemberPolicySnapshot) -> ResolvedAccess:
    if snapshot.include_admin_only or membership_has_full_matrix_access(snapshot.membership_role):
        merged = full_access_item_values()
        limits_ignored: dict[str, bool] = {k: False for k in merged}
    else:
        merged = merge_policy_cells(snapshot.policies)
        merged, limits_ignored = apply_limits(merged, snapshot.limits)

    items: dict[str, EffectiveItemAccess] = {}
    pairs: set[tuple[str, str]] = set()
    for item_id, value in merged.items():
        item = MATRIX_ITEMS[item_id]
        items[item_id] = EffectiveItemAccess(value=value, capped=limits_ignored.get(item_id, False))
        pairs.update(item.pairs_for_value(value))

    if snapshot.include_admin_only or membership_has_full_matrix_access(snapshot.membership_role):
        pairs.update(ADMIN_ONLY_CAPABILITY_PAIRS)

    # Hard lock: delete load is never grantable via matrix.
    assert not any(item_id in LOCKED_ITEM_IDS for item_id in merged)

    unknown = pairs - frozenset(CAPABILITIES)
    if unknown:
        raise ValueError(f"resolved unknown capabilities: {sorted(unknown)}")

    return ResolvedAccess(items=items, capability_pairs=frozenset(pairs))


def capability_allowed(snapshot: MemberPolicySnapshot, resource: str, action: str) -> bool:
    pair = (resource, action)
    if pair not in CAPABILITIES:
        return False
    return pair in resolve_access(snapshot).capability_pairs
