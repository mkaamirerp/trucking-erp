"""Effective access with per-item contributing policy names."""

from __future__ import annotations

from dataclasses import dataclass

from app.authz.catalog import CAPABILITIES
from app.authz.access_policies.matrix_items import (
    ADMIN_ONLY_CAPABILITY_PAIRS,
    MATRIX_ITEMS,
    CellValue,
    MatrixItem,
    default_cell_value,
)
from app.authz.access_policies.resolver import (
    MemberPolicySnapshot,
    PolicyCells,
    apply_limits,
    full_access_item_values,
    membership_has_full_matrix_access,
    normalize_policy_cell,
    rank_item_value,
    resolve_access,
)
from app.authz.access_policies.starter_specs import SYSTEM_ADMIN_POLICY_NAME


@dataclass(frozen=True)
class EffectiveItemOut:
    value: CellValue
    capped: bool
    source_policies: tuple[str, ...]


@dataclass(frozen=True)
class EffectiveAccessOut:
    items: dict[str, EffectiveItemOut]
    capability_pairs: frozenset[tuple[str, str]]


def _merge_named_policies(
    named: tuple[tuple[str, PolicyCells], ...],
) -> dict[str, tuple[CellValue, tuple[str, ...]]]:
    merged: dict[str, tuple[CellValue, list[str]]] = {}
    for item in MATRIX_ITEMS.values():
        if item.item_type == "X":
            continue
        best = default_cell_value(item)
        sources: list[str] = []
        for name, policy in named:
            raw = policy.values.get(item.id)
            if raw is None:
                continue
            candidate = normalize_policy_cell(item, raw)
            if rank_item_value(item, candidate) > rank_item_value(item, best):
                best = candidate
                sources = [name]
            elif rank_item_value(item, candidate) == rank_item_value(item, best) and rank_item_value(
                item, candidate
            ) > 0:
                if name not in sources:
                    sources.append(name)
        merged[item.id] = (best, tuple(sources))
    return {k: (v[0], tuple(v[1])) for k, v in merged.items()}


def resolve_effective_access(
    *,
    membership_role: str | None,
    named_policies: tuple[tuple[str, PolicyCells], ...],
    limits: dict[str, CellValue],
    include_admin_only: bool,
) -> EffectiveAccessOut:
    if include_admin_only or membership_has_full_matrix_access(membership_role):
        values = full_access_item_values()
        items = {
            item_id: EffectiveItemOut(value=value, capped=False, source_policies=(SYSTEM_ADMIN_POLICY_NAME,))
            for item_id, value in values.items()
        }
        snapshot = MemberPolicySnapshot(
            membership_role=membership_role,
            policies=tuple(c for _, c in named_policies),
            limits={},
            include_admin_only=include_admin_only,
        )
        pairs = resolve_access(snapshot).capability_pairs
        return EffectiveAccessOut(items=items, capability_pairs=pairs)

    merged = _merge_named_policies(named_policies)
    flat = {item_id: value for item_id, (value, _src) in merged.items()}
    capped_values, capped_flags = apply_limits(flat, limits)
    items: dict[str, EffectiveItemOut] = {}
    for item_id, value in capped_values.items():
        _val, sources = merged[item_id]
        items[item_id] = EffectiveItemOut(
            value=value,
            capped=capped_flags.get(item_id, False),
            source_policies=sources,
        )
    snapshot = MemberPolicySnapshot(
        membership_role=membership_role,
        policies=tuple(c for _, c in named_policies),
        limits=limits,
        include_admin_only=False,
    )
    pairs = resolve_access(snapshot).capability_pairs
    unknown = pairs - frozenset(CAPABILITIES)
    if unknown:
        raise ValueError(f"resolved unknown capabilities: {sorted(unknown)}")
    return EffectiveAccessOut(items=items, capability_pairs=pairs)
