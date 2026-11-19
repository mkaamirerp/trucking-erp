"""Stored Access Policies decide through Casbin; parity with the legacy resolver."""

from __future__ import annotations

from app.authz.casbin_stored import casbin_allowed, member_subject
from app.authz.catalog import CAPABILITY_PAIRS
from app.authz.matrix_items import MATRIX_ITEMS
from app.authz.policy_resolver import MemberPolicySnapshot, PolicyCells, capability_allowed

SUBJ = member_subject("tenant", 7)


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


def test_unknown_capability_denied():
    assert not casbin_allowed(_snap({}), tenant_id=5, subject=SUBJ, resource="nope", action="view")
