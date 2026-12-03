"""People directory service: audit (split from people_workspace.py, row 8)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.person_work_details import PersonWorkDetails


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


# People workspace correction flows shown in a person's history (audit_events, entity_type=person).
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
    """One People correction-history row, in the shape the router returns."""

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
) -> list[PeopleMaintenanceAuditRow]:
    """People correction-history rows from ``audit_events``, newest first."""
    from app.models.tenant import AuditEvent

    cap = max(1, min(int(limit), 200))
    off = max(0, int(offset))
    stmt = (
        select(AuditEvent)
        .where(
            AuditEvent.tenant_id == tenant_id,
            AuditEvent.module == "people",
            AuditEvent.entity_type == "person",
            AuditEvent.entity_id == str(int(person_id)),
            AuditEvent.action.in_(PEOPLE_MAINTENANCE_AUDIT_ACTIONS),
        )
        .order_by(AuditEvent.event_at.desc(), AuditEvent.id.desc())
        .offset(off)
        .limit(cap)
    )
    out: list[PeopleMaintenanceAuditRow] = []
    for r in list((await db.scalars(stmt)).all()):
        changed = r.changed_fields if isinstance(r.changed_fields, dict) else {}
        client = r.context_json.get("legacy") if isinstance(r.context_json, dict) else None
        client = client if isinstance(client, dict) else {}
        out.append(
            PeopleMaintenanceAuditRow(
                id=int(r.id),
                action=str(r.action),
                created_at=r.event_at,
                actor_user_id=int(r.actor_user_id) if r.actor_user_id is not None else None,
                ip=client.get("ip"),
                user_agent=client.get("user_agent"),
                details_json={"changed_keys": list(changed.keys()), "snapshot": changed},
            )
        )
    return out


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
    """Write People maintenance audit to ``audit_events``.

    ``required=True`` makes a failed audit insert raise, so the caller's transaction is not committed.
    Otherwise the writer treats it as best effort.
    """
    from fastapi.encoders import jsonable_encoder

    from app.services.audit_events import write_audit_event

    changed_fields = {}
    for k, v in jsonable_encoder(changed or {}).items():
        if isinstance(v, dict) and ("before" in v or "after" in v):
            changed_fields[str(k)] = {"before": v.get("before"), "after": v.get("after")}
        else:
            changed_fields[str(k)] = {"before": None, "after": v}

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
        context_json={"legacy": {"ip": ip or None, "user_agent": user_agent or None}},
        best_effort=not required,
    )
