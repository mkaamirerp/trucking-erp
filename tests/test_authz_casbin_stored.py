"""Stored Access Policies decide through Casbin; parity with the legacy resolver."""

from __future__ import annotations

from app.authz.access_policies.casbin_rows import casbin_allowed, member_subject
from app.authz.catalog import CAPABILITY_PAIRS
from app.authz.access_policies.matrix_items import MATRIX_ITEMS
from app.authz.access_policies.resolver import MemberPolicySnapshot, PolicyCells, resolve_access

SUBJ = member_subject("tenant", 7)


def capability_allowed(snapshot: MemberPolicySnapshot, resource: str, action: str) -> bool:
    """Parity oracle: the resolver's merged-and-capped pairs (row 16: Casbin is now the only decider)."""
    return (resource, action) in resolve_access(snapshot).capability_pairs


def _snap(values, limits=None):
    return MemberPolicySnapshot(
        membership_role="MEMBER", policies=(PolicyCells(values=values),), limits=limits or {}
    )


def _level_item():
    return next(i for i in MATRIX_ITEMS.values() if i.item_type == "L" and i.view_pairs and i.edit_extra_pairs)


def test_parity_with_legacy_resolver_for_view_and_edit():
    item = _level_item()
    for value in ("None", "View", "Edit"):
        snap = _snap({item.id: value})
        for res, act in sorted(CAPABILITY_PAIRS):
            assert casbin_allowed(snap, tenant_id=5, subject=SUBJ, resource=res, action=act) == capability_allowed(
                snap, res, act
            )


def test_limit_wins_and_default_is_deny():
    item = _level_item()
    res, act = item.edit_extra_pairs[0]
    assert casbin_allowed(_snap({item.id: "Edit"}), tenant_id=5, subject=SUBJ, resource=res, action=act)
    assert not casbin_allowed(
        _snap({item.id: "Edit"}, {item.id: "View"}), tenant_id=5, subject=SUBJ, resource=res, action=act
    )
    assert not casbin_allowed(_snap({}), tenant_id=5, subject=SUBJ, resource=res, action=act)


def test_limits_become_casbin_deny_rows_and_parity_holds_for_every_item_level_and_cap():
    from app.authz.access_policies.casbin_rows import build_member_enforcer, member_policy_rows
    levels = {"L": ("None", "View", "Edit"), "S": ("Off", "On")}
    checked = 0
    for item in MATRIX_ITEMS.values():
        if item.item_type == "X":
            continue
        for value in levels[item.item_type]:
            for cap in levels[item.item_type] if item.item_type == "L" else ("Off",):
                snap = _snap({item.id: value}, {item.id: cap})
                enforcer = build_member_enforcer(snap, tenant_id=5, subject=SUBJ)
                for res, act in sorted(CAPABILITY_PAIRS):
                    assert enforcer.enforce(SUBJ, "5", res, act) == capability_allowed(snap, res, act), (
                        item.id, value, cap, res, act,
                    )
                    checked += 1
    assert checked > 1000
    # a cap that removes pairs shows up as Casbin deny rows, and only for pairs the capped item grants
    item = _level_item()
    rows = member_policy_rows(_snap({item.id: "Edit"}, {item.id: "View"}), tenant_id=5, subject=SUBJ)
    denied = {tuple(r.split(", ")[3:5]) for r in rows if r.endswith(", deny")}
    assert denied <= set(item.edit_extra_pairs)
    assert all(r.split(", ")[1] == SUBJ for r in rows)


def test_unknown_capability_denied():
    assert not casbin_allowed(_snap({}), tenant_id=5, subject=SUBJ, resource="nope", action="view")
