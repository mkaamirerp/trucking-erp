"""People directory service: audit (split from people_workspace.py, row 8)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.person_work_details import PersonWorkDetails

logger = logging.getLogger(__name__)


# People workspace: audit diff for role-attached driver configuration (`person_work_details`).
DRIVER_ROLE_ATTACHED_CONFIG_AUDIT_FIELDS: tuple[str, ...] = (
    "employment_relationship_type",
    "driver_operating_subtype",
    "is_team_driver",
    "team_role_type",
    "provides_own_truck",
    "provides_own_trailer",
    "equipment_contribution_type",
    "insurance_commercial_approved",
)


def driver_role_attached_config_audit_snapshot(ext: PersonWorkDetails | None) -> dict[str, Any] | None:
    """JSON-friendly field snapshot for tenant audit (no ORM object)."""
    if ext is None:
        return None
    return {k: getattr(ext, k) for k in DRIVER_ROLE_ATTACHED_CONFIG_AUDIT_FIELDS}


def driver_role_attached_configuration_audit_diff(
    before: dict[str, Any] | None,
    after: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    changed: dict[str, dict[str, Any]] = {}
    for k in DRIVER_ROLE_ATTACHED_CONFIG_AUDIT_FIELDS:
        av = after.get(k)
        bv = before.get(k) if before is not None else None
        if bv != av:
            changed[k] = {"before": bv, "after": av}
    return changed


# People workspace correction flows that write to tenant_audit_logs (object_type=person).
PEOPLE_MAINTENANCE_AUDIT_ACTIONS: frozenset[str] = frozenset(
    {
        "people_core_patch",
        "people_driver_profile_patch",  # retired route (row 4); keep so past audit rows stay visible
        "people_compensation_patch",
        "people_oo_fuel_pricing_patch",
        "people_driver_role_configuration_patch",
        "people_disable",
        "people_reactivate",
        "people_suspend",
        "people_onboarding_person_created",
    }
)


@dataclass(frozen=True)
class PeopleMaintenanceAuditRow:
    """Compatibility row for People correction-history timeline (Slice 3).

    The router historically read `TenantAuditLog` rows and decoded `details_json`.
    During cutover we map `audit_events` into the same effective shape and merge
    with legacy rows (fallback) without changing the People API response.
    """

    id: int
    action: str
    created_at: datetime
    actor_user_id: int | None
    ip: str | None
    user_agent: str | None
    details_json: dict[str, Any]


async def list_people_maintenance_audit_entries(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[Any]:
    """Return People correction-history rows (newest first).

    Slice 3 contract:
    - Read `audit_events` first (canonical order: event_at desc, id desc).
    - Include legacy `tenant_audit_logs` rows as fallback during transition.
    - Preserve API output shape (router still decodes details_json).
    - Canonical combined ordering: created_at desc, id desc, with audit_events winning ties.
    """
    from app.models.tenant import AuditEvent, TenantAuditLog

    cap = max(1, min(int(limit), 200))
    off = max(0, int(offset))
    want = off + cap

    rows: list[tuple[tuple[float, int, int], PeopleMaintenanceAuditRow]] = []

    # 1) audit_events (preferred)
    new_stmt = (
        select(AuditEvent)
        .where(
            AuditEvent.tenant_id == tenant_id,
            AuditEvent.module == "people",
            AuditEvent.entity_type == "person",
            AuditEvent.entity_id == str(int(person_id)),
            AuditEvent.action.in_(PEOPLE_MAINTENANCE_AUDIT_ACTIONS),
        )
        .order_by(AuditEvent.event_at.desc(), AuditEvent.id.desc())
        .limit(want)
    )
    for r in list((await db.scalars(new_stmt)).all()):
        changed = r.changed_fields if isinstance(r.changed_fields, dict) else {}
        details: dict[str, Any] = {
            "changed_keys": list(changed.keys()),
            "snapshot": changed,
        }
        ip = None
        ua = None
        if isinstance(r.context_json, dict) and isinstance(r.context_json.get("legacy"), dict):
            legacy = r.context_json["legacy"]
            ip = legacy.get("ip")
            ua = legacy.get("user_agent")
        compat = PeopleMaintenanceAuditRow(
            id=int(r.id),
            action=str(r.action),
            created_at=r.event_at,
            actor_user_id=int(r.actor_user_id) if r.actor_user_id is not None else None,
            ip=ip,
            user_agent=ua,
            details_json=details,
        )
        rows.append(((-compat.created_at.timestamp(), 0, -compat.id), compat))

    # 2) legacy tenant_audit_logs fallback
    legacy_stmt = (
        select(TenantAuditLog)
        .where(
            TenantAuditLog.tenant_id == tenant_id,
            TenantAuditLog.object_type == "person",
            TenantAuditLog.object_id == str(int(person_id)),
            TenantAuditLog.action.in_(PEOPLE_MAINTENANCE_AUDIT_ACTIONS),
        )
        .order_by(TenantAuditLog.created_at.desc(), TenantAuditLog.id.desc())
        .limit(want)
    )
    for r in list((await db.scalars(legacy_stmt)).all()):
        compat = PeopleMaintenanceAuditRow(
            id=int(r.id),
            action=str(r.action),
            created_at=r.created_at,
            actor_user_id=int(r.actor_user_id) if r.actor_user_id is not None else None,
            ip=r.ip,
            user_agent=r.user_agent,
            details_json=(r.details_json if isinstance(r.details_json, dict) else {}),
        )
        rows.append(((-compat.created_at.timestamp(), 1, -compat.id), compat))

    rows.sort(key=lambda x: x[0])
    merged = [r for _k, r in rows]
    return merged[off : off + cap]


async def write_people_patch_audit(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    actor_user_id: int | None,
    changed: dict[str, Any],
    ip: str | None,
    user_agent: str | None,
    request_id: str | None = None,
    correlation_id: str | None = None,
    source: str = "ui",
    action: str = "people_core_patch",
    required: bool = False,
) -> None:
    """Write People maintenance audit.

    Default ``required=False``: best-effort (core People PATCH compatibility).
    Lifecycle Suspend/Disable/Reactivate must pass ``required=True`` so a failed
    ``tenant_audit_logs`` insert raises and the caller rolls back status change.
    """
    from fastapi.encoders import jsonable_encoder

    from app.models.tenant import TenantAuditLog

    row = TenantAuditLog(
        tenant_id=int(tenant_id),
        actor_user_id=actor_user_id,
        action=action[:64],
        object_type="person",
        object_id=str(int(person_id)),
        details_json=jsonable_encoder({"changed_keys": list(changed.keys()), "snapshot": changed}),
        ip=(ip or None),
        user_agent=(user_agent[:256] if user_agent else None),
    )
    if required:
        db.add(row)
        await db.flush()
    else:
        try:
            async with db.begin_nested():
                db.add(row)
        except Exception:
            logger.exception("%s audit insert failed; continuing", action)

    # Dual-write to audit_events remains best-effort (legacy compatibility).
    try:
        from app.services.audit_events import write_audit_event

        changed_fields = {}
        for k, v in (changed or {}).items():
            if isinstance(v, dict) and ("before" in v or "after" in v):
                before = v.get("before")
                after = v.get("after")
            else:
                before = None
                after = v
            changed_fields[str(k)] = {"before": before, "after": after}

        await write_audit_event(
            db,
            tenant_id=int(tenant_id),
            module="people",
            entity_type="person",
            entity_id=str(int(person_id)),
            action=action,
            source=source,
            actor_user_id=actor_user_id,
            request_id=request_id,
            correlation_id=correlation_id,
            changed_fields=changed_fields,
            context_json={
                "legacy": {
                    "ip": ip or None,
                    "user_agent": user_agent or None,
                }
            },
            best_effort=True,
        )
    except Exception:
        logger.exception("%s audit_events dual-write failed; continuing", action)
