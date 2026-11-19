"""Casbin decisions for company-editable Access Policies (stored in tenant DB tables).

Policies live in ``rbac_policies`` / ``rbac_policy_cells`` / ``rbac_member_*`` (per company).
This module turns one member's resolved policies into allow rows and asks the approved
Casbin model (``casbin/model.conf``) for the decision, so the DB table is the storage and
Casbin is the only engine that answers allow/deny.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from app.authz.catalog import CAPABILITY_PAIRS
from app.authz.loader import MODEL_PATH, PolicyLoadError
from app.authz.policy_resolver import MemberPolicySnapshot, resolve_access


def member_subject(source: str, member_id: int) -> str:
    return f"member:{source}:{int(member_id)}"


def build_member_enforcer(
    snapshot: MemberPolicySnapshot, *, tenant_id: int, subject: str
) -> object:
    """Fresh in-memory enforcer holding only this member's allow rows for this tenant."""
    try:
        import casbin
    except ImportError as exc:  # pragma: no cover
        raise PolicyLoadError("casbin package is not installed") from exc
    pairs = sorted(resolve_access(snapshot).capability_pairs)
    domain = str(int(tenant_id))
    lines = [f"p, {subject}, {domain}, {res}, {act}, allow" for res, act in pairs]
    with tempfile.TemporaryDirectory() as tmp:
        policy_file = Path(tmp) / "policy.csv"
        policy_file.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        try:
            return casbin.Enforcer(str(MODEL_PATH), str(policy_file))
        except (RuntimeError, ValueError) as exc:
            raise PolicyLoadError(f"casbin rejected stored policy: {exc}") from exc


def casbin_allowed(
    snapshot: MemberPolicySnapshot,
    *,
    tenant_id: int,
    subject: str,
    resource: str,
    action: str,
) -> bool:
    """True only when Casbin allows. Unknown capability or any error is a deny."""
    if (resource, action) not in CAPABILITY_PAIRS:
        return False
    enforcer = build_member_enforcer(snapshot, tenant_id=tenant_id, subject=subject)
    return enforcer.enforce(subject, str(int(tenant_id)), resource, action) is True
