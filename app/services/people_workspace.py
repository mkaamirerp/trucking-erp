"""People workspace: aggregate reads and operational-driver sync from canonical `people`."""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, exists, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.auth_identity import normalize_auth_email

from app.models.driver import Driver
from app.models.driver_person_extension import DriverPersonExtension
from app.models.person import (
    PEOPLE_STATUS_ACTIVE,
    PEOPLE_STATUS_DISABLED,
    PEOPLE_STATUS_SUSPENDED,
    PEOPLE_STATUSES,
    DriverProfile,
    Person,
    PersonRole,
)
from app.models.people_hire_packet import PeopleHirePacket
from app.models.person_application import PersonApplication
from app.models.platform import PlatformTenantUserMap, PlatformUser
from app.models.tenant_auth import TenantUser
from app.schemas.people_workspace import (
    CompensationSummary,
    DriverPersonExtensionSummary,
    DriverProfileSummary,
    LinkedPersonApplicationSummary,
    OperationalDriverSummary,
    PeopleDetailOut,
    PeopleListItemOut,
    PersonCredentialOut,
    PersonRoleSummary,
)
from app.models.person_credential import CREDENTIAL_TYPE_CDL, CREDENTIAL_TYPE_DOT_MEDICAL
from app.services.person_credentials import (
    cdl_state_from_credential,
    current_credential,
    dot_medical_expiry_from_credential,
    list_credentials_for_person,
)

logger = logging.getLogger(__name__)

# People SoT Checkpoint 1B — occupational roles only; never workspace Root Admin strings here.
FORBIDDEN_OCCUPATIONAL_ROLE_CODES: frozenset[str] = frozenset(
    {
        "OWNER",
        "ADMIN",
        "TENANT_ADMIN",
        "TENANT_OWNER",
        "TENANT_ROOT_ADMIN",
    }
)


def normalize_occupational_role_code(
    raw: str | None,
    *,
    allowed: frozenset[str] | None = None,
) -> str:
    """Return an allowed occupational role_code or OTHER. Raises ValueError for forbidden workspace roles."""
    from app.models.person_application import APPLICATION_TYPES

    code = (raw or "DRIVER").strip().upper()
    if code in FORBIDDEN_OCCUPATIONAL_ROLE_CODES:
        raise ValueError(f"role_code_not_occupational:{code}")
    catalog = allowed if allowed is not None else APPLICATION_TYPES
    if code not in catalog:
        return "OTHER"
    return code


def person_already_linked_before_materialization(app: PersonApplication) -> bool:
    """True when application already references a Person row (intake must not overwrite People)."""
    return app.person_id is not None


class OnboardingDocumentPromotionError(Exception):
    """Raised when approval cannot copy every intake file to People storage."""

    def __init__(self, failures: list[dict[str, str]]):
        self.failures = failures
        super().__init__(f"onboarding_document_promotion_failed:{len(failures)}")


_INTAKE_TAX_SECRET_KEYS = frozenset(
    {
        "ssn",
        "sin",
        "tax_id",
        "tax_id_number",
        "tax_id_sin",
        "tax_id_encrypted",
    }
)


def should_promote_intake_from_application_on_approve(
    app: PersonApplication,
    *,
    activate: bool,
) -> bool:
    """True on the SUBMITTED → APPROVED transition (including combined-mode early ``person_id``).

    Combined setup materializes ``person_id`` before approve; promotion must still run once on approve.
    Re-approve is blocked earlier in the router when ``app.status`` is already APPROVED.
    """
    if not activate:
        return False
    return str(app.status or "") != "APPROVED"


EMPLOYEE_NUMBER_ELIGIBLE_RELATIONSHIPS = frozenset({"company_driver", "owner_operator"})


def application_qualifies_for_employee_number(app: PersonApplication, person: Person) -> bool:
    """Company drivers and owner-operators on DRIVER onboarding approve only."""
    if str(app.application_type or "").strip().upper() != "DRIVER":
        return False
    if str(app.requested_role_code or "").strip().upper() != "DRIVER":
        return False
    ert = (person.employment_relationship_type or "").strip().lower()
    if not ert:
        intake = app.intake_payload if isinstance(app.intake_payload, dict) else {}
        raw = intake.get("employment_relationship_type") or intake.get("employment_type")
        ert = str(raw or "").strip().lower()
    return ert in EMPLOYEE_NUMBER_ELIGIBLE_RELATIONSHIPS


async def assign_employee_number_on_first_approve(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
    app: PersonApplication,
    actor_user_id: int,
) -> int | None:
    """Mint from ``people_employee_number_seq`` once; idempotent when already set."""
    if person.employee_number is not None:
        return int(person.employee_number)
    if not application_qualifies_for_employee_number(app, person):
        return None
    locked = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person.id)
        .with_for_update()
    )
    if locked is None:
        raise ValueError("person_missing_for_employee_number")
    if locked.employee_number is not None:
        person.employee_number = locked.employee_number
        return int(locked.employee_number)
    next_val = int((await db.execute(text("SELECT nextval('people_employee_number_seq')"))).scalar_one())
    locked.employee_number = next_val
    person.employee_number = next_val
    await write_people_patch_audit(
        db,
        tenant_id=tenant_id,
        person_id=int(locked.id),
        actor_user_id=actor_user_id,
        changed={"employee_number": {"before": None, "after": next_val}},
        ip=None,
        user_agent=None,
        action="people_employee_number_mint",
        required=True,
    )
    return next_val


def person_primary_phone_for_display(person: Person) -> str | None:
    """Dispatch/People list hint: prefer ``mobile_phone``, then home/work, then legacy ``phone``."""
    for attr in ("mobile_phone", "home_phone", "work_phone", "phone"):
        raw = getattr(person, attr, None)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    return None


OPERATIONAL_DRIVER_ROLE_CODE = "DRIVER"


def apply_people_first_dispatch_roster_filters(stmt, *, tenant_id: int, include_inactive: bool):
    """Restrict dispatch driver reads: legacy unlinked ``drivers`` or People ACTIVE + DRIVER role.

    ``driver_id`` remains the persistence key; roster eligibility follows ``people.status`` when linked.
    """
    if include_inactive:
        return stmt
    active_driver_role = (
        select(1)
        .select_from(PersonRole)
        .where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == Driver.person_id,
            PersonRole.is_active.is_(True),
            func.upper(PersonRole.role_code) == OPERATIONAL_DRIVER_ROLE_CODE,
        )
        .correlate(Driver)
    )
    return stmt.outerjoin(
        Person,
        and_(Person.tenant_id == Driver.tenant_id, Person.id == Driver.person_id),
    ).where(
        or_(
            and_(Driver.person_id.is_(None), Driver.is_active.is_(True)),
            and_(
                Driver.person_id.isnot(None),
                Driver.is_active.is_(True),
                Person.status == PEOPLE_STATUS_ACTIVE,
                exists(active_driver_role),
            ),
        )
    )


def trip_driver_display_name(first_name: str | None, last_name: str | None) -> str | None:
    """Read-model label for a Trip's driver. Does not write Load assignment columns."""
    name = " ".join(part for part in ((first_name or "").strip(), (last_name or "").strip()) if part)
    return name or None


def trip_driver_display_name_from_join(
    *,
    driver_person_id: int | None,
    driver_first: str | None,
    driver_last: str | None,
    person_first: str | None,
    person_last: str | None,
) -> str | None:
    """Prefer ``people`` name when the operational driver row is People-linked."""
    if driver_person_id is not None and person_first is not None:
        return trip_driver_display_name(person_first, person_last)
    return trip_driver_display_name(driver_first, driver_last)


async def batch_people_for_operational_drivers(
    db: AsyncSession,
    tenant_id: int,
    drivers: list[Driver],
) -> dict[int, Person]:
    """Batch-load ``people`` rows for operational drivers that have ``person_id`` set."""
    person_ids = {int(d.person_id) for d in drivers if d.person_id is not None}
    if not person_ids:
        return {}
    rows = list(
        (
            await db.scalars(
                select(Person).where(
                    Person.tenant_id == tenant_id,
                    Person.id.in_(person_ids),
                )
            )
        ).all()
    )
    return {int(p.id): p for p in rows}


async def batch_driver_profiles_for_people(
    db: AsyncSession,
    tenant_id: int,
    person_ids: set[int],
) -> dict[int, DriverProfile]:
    """Batch-load ``driver_profiles`` for People-linked operational drivers."""
    if not person_ids:
        return {}
    rows = list(
        (
            await db.scalars(
                select(DriverProfile).where(
                    DriverProfile.tenant_id == tenant_id,
                    DriverProfile.person_id.in_(person_ids),
                )
            )
        ).all()
    )
    return {int(r.person_id): r for r in rows}


def operational_driver_contact_for_read_model(
    driver: Driver,
    person: Person | None,
) -> dict[str, str | int | None]:
    """Nested driver / dispatch label contact fields; People canonical when linked."""
    from app.schemas.driver import driver_row_to_list_out

    row = driver_row_to_list_out(driver, person=person)
    return {
        "id": int(driver.id),
        "first_name": row.first_name,
        "last_name": row.last_name,
        "phone": row.phone,
        "email": row.email,
    }


def workflow_intake_dict(app: PersonApplication) -> dict:
    raw = app.intake_payload
    return dict(raw) if isinstance(raw, dict) else {}


def intake_payload_scalar(intake: dict, *keys: str) -> str | None:
    for key in keys:
        raw = intake.get(key)
        if raw is None:
            continue
        text = str(raw).strip()
        if text:
            return text
    return None


def person_application_admin_list_contact(
    app: PersonApplication,
    person: Person | None,
) -> dict[str, str | None]:
    """Admin application queue: show canonical People contact when ``person_id`` is linked."""
    intake = workflow_intake_dict(app)

    def _from_intake(*keys: str) -> str | None:
        return intake_payload_scalar(intake, *keys)

    if app.person_id is None or person is None:
        return {
            "first_name": _from_intake("first_name"),
            "last_name": _from_intake("last_name"),
            "email": _from_intake("email"),
            "phone": _from_intake("phone"),
        }

    def _from_person(field: str) -> str | None:
        raw = getattr(person, field, None)
        if raw is None:
            return None
        text = str(raw).strip()
        return text if text else None

    from app.schemas.driver import _person_primary_phone_for_overlay

    return {
        "first_name": _from_person("first_name"),
        "last_name": _from_person("last_name"),
        "email": _from_person("email"),
        "phone": _person_primary_phone_for_overlay(person),
    }


async def overlay_nested_drivers_on_load_responses(
    db: AsyncSession,
    tenant_id: int,
    items: list,
) -> list:
    """Replace ``LoadResponse.driver`` nested contact with People overlay when linked."""
    from app.schemas.load import LoadResponse, NestedDriver

    if not items:
        return items
    driver_ids: set[int] = set()
    for item in items:
        if isinstance(item, LoadResponse):
            if item.driver is not None:
                driver_ids.add(int(item.driver.id))
            elif item.driver_id is not None:
                driver_ids.add(int(item.driver_id))
    if not driver_ids:
        return items
    driver_rows = list(
        (
            await db.scalars(
                select(Driver).where(
                    Driver.tenant_id == tenant_id,
                    Driver.id.in_(driver_ids),
                )
            )
        ).all()
    )
    driver_by_id = {int(d.id): d for d in driver_rows}
    people_by_id = await batch_people_for_operational_drivers(db, tenant_id, driver_rows)
    out: list = []
    for item in items:
        if not isinstance(item, LoadResponse):
            out.append(item)
            continue
        did = int(item.driver.id) if item.driver is not None else (
            int(item.driver_id) if item.driver_id is not None else None
        )
        if did is None:
            out.append(item)
            continue
        d = driver_by_id.get(did)
        if d is None:
            out.append(item)
            continue
        person = people_by_id.get(int(d.person_id)) if d.person_id is not None else None
        nd = NestedDriver.model_validate(operational_driver_contact_for_read_model(d, person))
        out.append(item.model_copy(update={"driver": nd}))
    return out

APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE = (
    "This email is already in use. If you have already applied, please contact us for help."
)


async def assert_applicant_intake_email_available_for_application(
    db: AsyncSession,
    *,
    tenant_id: int,
    application_id: int,
    email: str | None,
    linked_person_id: int | None = None,
) -> None:
    """Block applicant save when email belongs to another person or open application (People SoT)."""
    norm = normalize_auth_email(email)
    if not norm:
        return

    person_stmt = select(Person.id).where(
        Person.tenant_id == tenant_id,
        func.lower(func.trim(Person.email)) == norm,
    )
    if linked_person_id is not None:
        person_stmt = person_stmt.where(Person.id != linked_person_id)
    if await db.scalar(person_stmt.limit(1)) is not None:
        raise ValueError("applicant_email_in_use")

    intake_email_norm = func.lower(func.trim(PersonApplication.intake_payload["email"].astext))
    app_stmt = (
        select(PersonApplication.id)
        .where(
            PersonApplication.tenant_id == tenant_id,
            PersonApplication.id != application_id,
            PersonApplication.status.in_(("DRAFT", "SUBMITTED")),
            intake_email_norm == norm,
        )
        .limit(1)
    )
    if await db.scalar(app_stmt) is not None:
        raise ValueError("applicant_email_in_use")


async def assert_people_email_unique_within_tenant(
    db: AsyncSession,
    *,
    tenant_id: int,
    email: str | None,
    exclude_person_id: int | None = None,
) -> None:
    """Ensure no other Person in this tenant has the same normalized email.

    Empty or whitespace-only email is skipped (NULL / no email is allowed on multiple rows).
    Raises ValueError(``people_email_duplicate``) on conflict.
    """
    norm = normalize_auth_email(email)
    if not norm:
        return
    stmt = select(Person.id).where(
        Person.tenant_id == tenant_id,
        func.lower(func.trim(Person.email)) == norm,
    )
    if exclude_person_id is not None:
        stmt = stmt.where(Person.id != exclude_person_id)
    existing = await db.scalar(stmt.limit(1))
    if existing is not None:
        raise ValueError("people_email_duplicate")


async def resolve_person_for_application_materialization(
    db: AsyncSession,
    app: PersonApplication,
    *,
    people_fields: dict[str, Any],
) -> Person:
    """Load linked Person or create a new row. Never match or merge by contact email (People SoT §3)."""
    if app.person_id is not None:
        person = await db.scalar(
            select(Person).where(
                Person.id == app.person_id,
                Person.tenant_id == app.tenant_id,
            )
        )
        if person is None:
            raise ValueError("application_person_missing")
        return person

    await assert_people_email_unique_within_tenant(
        db,
        tenant_id=app.tenant_id,
        email=people_fields.get("email"),
        exclude_person_id=None,
    )

    person = Person(tenant_id=app.tenant_id, **people_fields)
    db.add(person)
    try:
        await db.flush()
    except IntegrityError as exc:
        if "uq_people_tenant_email_norm" in str(exc.orig or exc):
            raise ValueError("people_email_duplicate") from exc
        raise
    app.person_id = person.id
    return person


async def reconcile_tenant_user_person_id_from_platform_user(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_user_id: int,
    platform_user_id: str,
) -> bool:
    """Align ``tenant_users.person_id`` with the Person row linked by ``platform_user_id``.

    Sets ``person_id`` only when it is currently null. Never merges People by email.
    Raises ``ValueError('identity_link_conflict')`` when an existing ``person_id`` disagrees
    with the Person row for this ``platform_user_id``.
    """
    person = await db.scalar(
        select(Person).where(
            Person.tenant_id == tenant_id,
            Person.platform_user_id == str(platform_user_id),
        )
    )
    tenant_user = await db.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == tenant_id,
            TenantUser.id == tenant_user_id,
        )
    )
    if tenant_user is None or person is None:
        return False
    if tenant_user.person_id is None:
        tenant_user.person_id = person.id
        await db.flush()
        return True
    if int(tenant_user.person_id) == int(person.id):
        return False
    raise ValueError("identity_link_conflict")


async def assert_tenant_user_matches_person_platform_link(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_user: TenantUser,
) -> None:
    """Verify ``tenant_users.person_id`` and ``people.platform_user_id`` agree when both are set."""
    if tenant_user.person_id is None:
        return
    person = await db.scalar(
        select(Person).where(
            Person.tenant_id == tenant_id,
            Person.id == tenant_user.person_id,
        )
    )
    if person is None:
        raise ValueError("identity_link_orphan_tenant_user_person_id")
    if person.platform_user_id is None:
        return
    pmap = await db.scalar(
        select(PlatformTenantUserMap).where(
            PlatformTenantUserMap.tenant_id == tenant_id,
            PlatformTenantUserMap.tenant_user_id == tenant_user.id,
        )
    )
    if pmap is None:
        return
    if str(person.platform_user_id) != str(pmap.platform_user_id):
        raise ValueError("identity_link_platform_user_mismatch")


async def reconcile_workspace_identity_links_for_auth(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_user_id: int,
    platform_user_id: str,
) -> bool:
    """Checkpoint 1C: after login or invite accept, fill **null** ``tenant_users.person_id`` only.

    Uses the Person row that already has ``people.platform_user_id`` for this login.
    Does **not** write ``people`` (no ``platform_user_id`` backfill — that requires audited
    People maintenance or provisioning). Never merges by email.
    """
    return await reconcile_tenant_user_person_id_from_platform_user(
        db,
        tenant_id=tenant_id,
        tenant_user_id=tenant_user_id,
        platform_user_id=platform_user_id,
    )


def _workspace_invite_person_name_parts(platform_user: PlatformUser) -> tuple[str, str]:
    first = (platform_user.first_name or "").strip()
    last = (platform_user.last_name or "").strip()
    if not first and not last:
        local = (platform_user.email or "").split("@", 1)[0].strip()
        first = local or "User"
        last = "Invited"
    elif not first:
        first = last
        last = "Invited"
    elif not last:
        last = "User"
    return first, last


async def find_or_create_person_for_workspace_invite(
    db: AsyncSession,
    *,
    tenant_id: int,
    platform_user: PlatformUser,
    actor_user_id: int | None,
) -> tuple[Person, bool]:
    """Find-or-create ``people`` by ``platform_user_id`` (never merges by email alone).

    A login (``tenant_users``) is created *from* a person: callers use this before inserting the login so
    ``tenant_users.person_id`` (NOT NULL) is always set. Returns ``(person, created)``.
    Raises ``ValueError('people_email_duplicate')``.
    """
    uid = str(platform_user.id)
    person = await db.scalar(
        select(Person).where(
            Person.tenant_id == tenant_id,
            Person.platform_user_id == uid,
        )
    )
    if person is not None:
        return person, False
    first_name, last_name = _workspace_invite_person_name_parts(platform_user)
    email = (platform_user.email or "").strip() or None
    await assert_people_email_unique_within_tenant(
        db,
        tenant_id=tenant_id,
        email=email,
        exclude_person_id=None,
    )
    person = Person(
        tenant_id=tenant_id,
        platform_user_id=uid,
        first_name=first_name,
        last_name=last_name,
        email=email,
        status=PEOPLE_STATUS_ACTIVE,
    )
    db.add(person)
    try:
        await db.flush()
    except IntegrityError as exc:
        if "uq_people_tenant_email_norm" in str(exc.orig or exc):
            raise ValueError("people_email_duplicate") from exc
        raise
    if actor_user_id is not None:
        created_snapshot = {
            "platform_user_id": {"before": None, "after": uid},
            "first_name": {"before": None, "after": first_name},
            "last_name": {"before": None, "after": last_name},
            "email": {"before": None, "after": email},
        }
        await write_people_patch_audit(
            db,
            tenant_id=tenant_id,
            person_id=int(person.id),
            actor_user_id=actor_user_id,
            changed=created_snapshot,
            ip=None,
            user_agent=None,
            action="people_workspace_user_invite_person_created",
            required=True,
        )
    return person, True


async def ensure_person_linked_for_workspace_user_invite(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_user: TenantUser,
    platform_user: PlatformUser,
    actor_user_id: int | None,
) -> Person:
    """Checkpoint 1B: find-or-create ``people`` by ``platform_user_id`` on admin workspace invite.

    Links ``tenant_users.person_id`` when null (legacy rows). Never merges by email alone. Raises
    ``ValueError('people_email_duplicate')`` or ``ValueError('identity_link_conflict')``.
    """
    uid = str(platform_user.id)
    person, created = await find_or_create_person_for_workspace_invite(
        db, tenant_id=tenant_id, platform_user=platform_user, actor_user_id=actor_user_id
    )
    if tenant_user.person_id is None:
        tenant_user.person_id = int(person.id)
        await db.flush()
    elif int(tenant_user.person_id) != int(person.id):
        raise ValueError("identity_link_conflict")

    if not created:
        await reconcile_tenant_user_person_id_from_platform_user(
            db,
            tenant_id=tenant_id,
            tenant_user_id=int(tenant_user.id),
            platform_user_id=uid,
        )
    return person


# People workspace: audit diff for role-attached driver configuration (`driver_person_extensions`).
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


def driver_role_attached_config_audit_snapshot(ext: DriverPersonExtension | None) -> dict[str, Any] | None:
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
        "people_driver_profile_patch",
        "people_compensation_patch",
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


def _dec_str(v: Decimal | None) -> str | None:
    if v is None:
        return None
    return format(v, "f").rstrip("0").rstrip(".") if "." in format(v, "f") else str(v)


PEOPLE_PATCH_NON_NULL_BOOLEAN_FIELDS: frozenset[str] = frozenset(
    {
        "is_team_driver",
        "provides_own_truck",
        "provides_own_trailer",
        "insurance_commercial_approved",
        "agree_info_accurate",
        "agree_background_check",
        "agree_dot_compliance",
    }
)


def validate_people_core_patch_field_value(key: str, new_val: object) -> None:
    """Map invalid PATCH payloads to stable ValueError codes (router → HTTP 422)."""
    if key in ("first_name", "last_name"):
        if new_val is None or (isinstance(new_val, str) and not str(new_val).strip()):
            raise ValueError(f"{key}_cannot_be_empty")
    if key in PEOPLE_PATCH_NON_NULL_BOOLEAN_FIELDS and new_val is None:
        raise ValueError(f"{key}_cannot_be_null")
    if key == "tax_id_last4" and new_val is not None:
        digits = _digits_only(str(new_val))
        if len(digits) != 4:
            raise ValueError("tax_id_last4_invalid")
    if key == "tax_id_type" and new_val is not None:
        norm = str(new_val).strip().upper()
        if norm and norm not in {"SSN", "SIN"}:
            raise ValueError("tax_id_type_invalid")


async def sync_driver_profile_license_from_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
    changed_keys: set[str],
) -> bool:
    """Mirror the three overlapping licence scalars onto ``driver_profiles`` when People core patch changes them."""
    from app.schemas.people_workspace import PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE

    if not changed_keys & PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE:
        return False
    profile = await db.scalar(
        select(DriverProfile).where(
            DriverProfile.tenant_id == tenant_id,
            DriverProfile.person_id == person.id,
        )
    )
    if profile is None:
        return False
    cdl = await current_credential(
        db, tenant_id=tenant_id, person_id=int(person.id), credential_type=CREDENTIAL_TYPE_CDL
    )
    state = cdl_state_from_credential(cdl)
    if "driver_license_number" in changed_keys:
        profile.license_number = state.get("driver_license_number")
    if "license_region" in changed_keys:
        profile.license_region = state.get("license_region")
    if "license_expiry" in changed_keys:
        profile.license_expiry = state.get("license_expiry")
    return True


async def sync_operational_drivers_core_from_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
) -> list[int]:
    """Return active linked ``drivers.id`` values; **does not** copy People contact onto ``drivers`` (D1 stop-write)."""
    result = await db.scalars(
        select(Driver.id).where(
            Driver.tenant_id == tenant_id,
            Driver.person_id == person.id,
            Driver.is_active.is_(True),
        )
    )
    return [int(x) for x in result.all()]


async def person_has_active_driver_role(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
) -> bool:
    row = await db.scalar(
        select(PersonRole.id).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == person_id,
            PersonRole.is_active.is_(True),
            func.upper(PersonRole.role_code) == "DRIVER",
        )
    )
    return row is not None


def summarize_active_person_roles(active_rows: list[PersonRole]) -> tuple[list[str], str | None]:
    """List-oriented active roles: primary first, then newest attach, then role_code, id (stable).

    Caller passes **active** `PersonRole` rows only (``is_active`` is True).
    """
    if not active_rows:
        return [], None

    def _key(r: PersonRole) -> tuple[bool, float, str, int]:
        ca = r.created_at
        if ca is None:
            ts = 0.0
        elif ca.tzinfo is None:
            ts = ca.replace(tzinfo=timezone.utc).timestamp()
        else:
            ts = ca.timestamp()
        return (bool(r.is_primary), ts, r.role_code, int(r.id))

    ordered = sorted(active_rows, key=_key, reverse=True)
    codes = [r.role_code for r in ordered]
    primary = next((r.role_code for r in ordered if r.is_primary), None)
    return codes, primary


def _file_meta_matches(meta: dict, file_id: str) -> bool:
    sk = meta.get("storage_key") or meta.get("file_id")
    return sk == file_id or meta.get("file_id") == file_id


def resolve_hire_application_file_from_intake(
    intake: dict | None,
    file_id: str,
) -> tuple[str, str, str | None] | None:
    """Return (storage_key, module, filename) when ``file_id`` is in frozen intake."""
    data = intake or {}
    files = data.get("files") or {}
    if isinstance(files, dict):
        for key, meta in files.items():
            if not isinstance(meta, dict):
                continue
            sk = meta.get("storage_key") or meta.get("file_id")
            if sk and (sk == file_id or meta.get("file_id") == file_id):
                return str(sk), "applicant_dl", meta.get("original_filename") if isinstance(meta.get("original_filename"), str) else None
    documents = data.get("documents") or {}
    if isinstance(documents, dict):
        for meta in documents.values():
            if isinstance(meta, dict) and _file_meta_matches(meta, file_id):
                sk = meta.get("storage_key") or meta.get("file_id")
                if sk:
                    fn = meta.get("original_filename") if isinstance(meta.get("original_filename"), str) else None
                    return str(sk), "applicant_docs", fn
    return None


async def build_people_list_items_out(
    db: AsyncSession,
    *,
    tenant_id: int,
    people: list[Person],
    owner_person_ids: set[int] | None = None,
) -> list[PeopleListItemOut]:
    """Batch-load active roles for list rows (no N+1)."""
    if not people:
        return []
    ids = [int(p.id) for p in people]
    role_result = await db.scalars(
        select(PersonRole).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id.in_(ids),
            PersonRole.is_active.is_(True),
        )
    )
    by_pid: dict[int, list[PersonRole]] = {}
    for pr in role_result.all():
        by_pid.setdefault(int(pr.person_id), []).append(pr)

    packets_by_pid = await batch_latest_hire_packets_for_people(db, tenant_id=tenant_id, person_ids=ids)

    out: list[PeopleListItemOut] = []
    for p in people:
        pid = int(p.id)
        codes, primary = summarize_active_person_roles(by_pid.get(pid, []))
        is_owner = bool(owner_person_ids and pid in owner_person_ids)
        packet_row = packets_by_pid.get(pid)
        latest_app_summary = hire_packet_linked_application_summary(packet_row) if packet_row is not None else None
        base = PeopleListItemOut.model_validate(p)
        out.append(
            base.model_copy(
                update={
                    "phone": person_primary_phone_for_display(p),
                    "active_role_codes": codes,
                    "primary_role_code": primary,
                    "latest_application": latest_app_summary,
                    "is_owner": is_owner,
                }
            )
        )
    return out


async def build_people_detail_out(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
) -> PeopleDetailOut:
    roles_result = await db.scalars(
        select(PersonRole).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == person.id,
        )
    )
    role_rows = list(roles_result.all())
    # Stable ordering: active first, primary first, newest attached first, then id desc.

    def _role_sort_key(r: PersonRole) -> tuple[bool, bool, float, int]:
        ca = r.created_at
        if ca is None:
            ts = 0.0
        else:
            if ca.tzinfo is None:
                ca = ca.replace(tzinfo=timezone.utc)
            ts = ca.timestamp()
        return (bool(r.is_active), bool(r.is_primary), ts, int(r.id))

    role_rows.sort(key=_role_sort_key, reverse=True)
    roles = [
        PersonRoleSummary(
            id=int(r.id),
            role_code=r.role_code,
            is_primary=bool(r.is_primary),
            is_active=bool(r.is_active),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in role_rows
    ]

    active_rows = [r for r in role_rows if r.is_active]
    active_role_codes, primary_role_code = summarize_active_person_roles(active_rows)

    dp = await db.scalar(
        select(DriverProfile).where(
            DriverProfile.tenant_id == tenant_id,
            DriverProfile.person_id == person.id,
        )
    )
    driver_profile: DriverProfileSummary | None = None
    if dp:
        driver_profile = DriverProfileSummary(
            license_number=dp.license_number,
            license_region=dp.license_region,
            license_expiry=dp.license_expiry,
            is_active=bool(dp.is_active),
        )

    ext = await db.scalar(
        select(DriverPersonExtension).where(
            DriverPersonExtension.tenant_id == tenant_id,
            DriverPersonExtension.person_id == person.id,
        )
    )
    driver_ext: DriverPersonExtensionSummary | None = None
    if ext:
        driver_ext = DriverPersonExtensionSummary(
            employment_relationship_type=ext.employment_relationship_type,
            driver_operating_subtype=ext.driver_operating_subtype,
            is_team_driver=bool(ext.is_team_driver),
            provides_own_truck=bool(ext.provides_own_truck),
            provides_own_trailer=bool(ext.provides_own_trailer),
            equipment_contribution_type=ext.equipment_contribution_type,
            insurance_commercial_approved=bool(ext.insurance_commercial_approved),
        )

    drv_result = await db.scalars(
        select(Driver).where(
            Driver.tenant_id == tenant_id,
            Driver.person_id == person.id,
        ).order_by(Driver.id.asc())
    )
    operational: list[OperationalDriverSummary] = []
    for d in drv_result.all():
        operational.append(
            OperationalDriverSummary(
                driver_id=int(d.id),
                is_active=bool(d.is_active),
                first_name=person.first_name,
                last_name=person.last_name,
                payee_id=int(d.payee_id) if d.payee_id is not None else None,
            )
        )

    from app.services.driver_compensation_setup import get_driver_compensation_setup

    comp_raw = await get_driver_compensation_setup(db, tenant_id=tenant_id, person_id=int(person.id))
    compensation = CompensationSummary(
        payee_id=comp_raw.payee_id,
        worker_type=comp_raw.worker_type,
        gross_calc_type=comp_raw.gross_calc_type,
        hourly_rate=_dec_str(comp_raw.hourly_rate) if comp_raw.hourly_rate is not None else None,
        cpm_loaded=_dec_str(comp_raw.cpm_loaded) if comp_raw.cpm_loaded is not None else None,
        cpm_empty=_dec_str(comp_raw.cpm_empty) if comp_raw.cpm_empty is not None else None,
        percent_rate=_dec_str(comp_raw.percent_rate) if comp_raw.percent_rate is not None else None,
        salary_amount=_dec_str(comp_raw.salary_amount) if comp_raw.salary_amount is not None else None,
        flat_amount=_dec_str(comp_raw.flat_amount) if comp_raw.flat_amount is not None else None,
        settlement_frequency=comp_raw.settlement_frequency,
        participates_in_fuel_discount_program=comp_raw.participates_in_fuel_discount_program,
        dispatch_fee_enabled=comp_raw.dispatch_fee_enabled,
        dispatch_fee_rate=_dec_str(comp_raw.dispatch_fee_rate),
        dispatch_fee_basis=comp_raw.dispatch_fee_basis,
        effective_from=comp_raw.effective_from,
        scheduled_change_effective_from=comp_raw.scheduled_change_effective_from,
    )

    hire_packet = await load_people_hire_packet_for_person(
        db, tenant_id=tenant_id, person_id=int(person.id)
    )
    latest_application: LinkedPersonApplicationSummary | None = None
    if hire_packet is not None:
        latest_application = hire_packet_linked_application_summary(hire_packet)

    cred_rows = await list_credentials_for_person(db, tenant_id=tenant_id, person_id=int(person.id))
    cdl = await current_credential(
        db, tenant_id=tenant_id, person_id=int(person.id), credential_type=CREDENTIAL_TYPE_CDL
    )
    dot = await current_credential(
        db, tenant_id=tenant_id, person_id=int(person.id), credential_type=CREDENTIAL_TYPE_DOT_MEDICAL
    )
    cdl_fields = cdl_state_from_credential(cdl)
    dot_expiry = dot_medical_expiry_from_credential(dot)
    credentials_out = [PersonCredentialOut.model_validate(row) for row in cred_rows]

    return PeopleDetailOut(
        id=int(person.id),
        tenant_id=int(person.tenant_id),
        user_id=str(person.user_id),
        employee_number=person.employee_number,
        first_name=person.first_name,
        last_name=person.last_name,
        middle_name=person.middle_name,
        date_of_birth=person.date_of_birth,
        sex=person.sex,
        height=person.height,
        phone=person_primary_phone_for_display(person),
        mobile_phone=person.mobile_phone,
        home_phone=person.home_phone,
        work_phone=person.work_phone,
        emergency_contact_name=person.emergency_contact_name,
        emergency_contact_relationship=person.emergency_contact_relationship,
        emergency_contact_phone=person.emergency_contact_phone,
        nationality=person.nationality,
        tax_id_last4=person.tax_id_last4,
        tax_id_type=person.tax_id_type,
        tax_id_country=person.tax_id_country,
        driver_license_number=cdl_fields["driver_license_number"],
        license_region=cdl_fields["license_region"],
        license_issuing_country=cdl_fields["license_issuing_country"],
        license_issue_date=cdl_fields["license_issue_date"],
        license_expiry=cdl_fields["license_expiry"],
        cdl_class=cdl_fields["cdl_class"],
        endorsements=cdl_fields["endorsements"],
        restrictions=cdl_fields["restrictions"],
        conditions=cdl_fields["conditions"],
        dot_medical_card_expiry=dot_expiry,
        years_experience=person.years_experience,
        total_miles=person.total_miles,
        equipment_types=person.equipment_types,
        accidents_last_3_years=person.accidents_last_3_years,
        violations_last_3_years=person.violations_last_3_years,
        employment_relationship_type=person.employment_relationship_type,
        driver_operating_subtype=person.driver_operating_subtype,
        is_team_driver=person.is_team_driver,
        team_role_type=person.team_role_type,
        provides_own_truck=person.provides_own_truck,
        provides_own_trailer=person.provides_own_trailer,
        equipment_contribution_type=person.equipment_contribution_type,
        insurance_commercial_approved=person.insurance_commercial_approved,
        hire_date=person.hire_date,
        termination_date=person.termination_date,
        agree_info_accurate=person.agree_info_accurate,
        agree_background_check=person.agree_background_check,
        agree_dot_compliance=person.agree_dot_compliance,
        application_compliance_acknowledged_at=person.application_compliance_acknowledged_at,
        employment_history=person.employment_history,
        personal_references=person.personal_references,
        email=person.email,
        city=person.city,
        region=person.region,
        status=str(person.status or PEOPLE_STATUS_ACTIVE),
        created_at=person.created_at,
        updated_at=person.updated_at,
        active_role_codes=active_role_codes,
        primary_role_code=primary_role_code,
        street_address=person.street_address,
        postal_code=person.postal_code,
        zip_code=person.zip_code,
        country=person.country,
        notes=person.notes,
        platform_user_id=person.platform_user_id,
        roles=roles,
        driver_profile=driver_profile,
        driver_person_extension=driver_ext,
        operational_drivers=operational,
        compensation=compensation,
        latest_application=latest_application,
        credentials=credentials_out,
    )


def normalize_user_id_search_term(term: str) -> str | None:
    """Exact-match user_id search: optional truckerp| prefix, 24 hex (case-insensitive)."""
    raw = term.strip()
    if raw.lower().startswith("truckerp|"):
        raw = raw.split("|", 1)[1].strip()
    if len(raw) != 24:
        return None
    lowered = raw.lower()
    if not all(c in "0123456789abcdef" for c in lowered):
        return None
    return lowered


def people_search_filter(stmt: Any, *, q: str) -> Any:
    """Apply case-insensitive search on name / email / phone; exact match on employee_number and user_id."""
    term = q.strip()
    pattern = f"%{term}%"
    clauses = [
        Person.first_name.ilike(pattern),
        Person.last_name.ilike(pattern),
        Person.middle_name.ilike(pattern),
        Person.email.ilike(pattern),
        Person.phone.ilike(pattern),
        Person.mobile_phone.ilike(pattern),
        Person.home_phone.ilike(pattern),
        Person.work_phone.ilike(pattern),
    ]
    if term.isdigit():
        clauses.append(Person.employee_number == int(term))
    user_id_term = normalize_user_id_search_term(term)
    if user_id_term is not None:
        clauses.append(Person.user_id == user_id_term)
    return stmt.where(or_(*clauses))


def people_default_list_filter(stmt: Any) -> Any:
    """Default People list: ACTIVE + SUSPENDED (excludes DISABLED)."""
    return stmt.where(
        Person.status.in_((PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_SUSPENDED))
    )


def people_active_only_filter(stmt: Any) -> Any:
    """Backward-compatible alias — default list excludes DISABLED only."""
    return people_default_list_filter(stmt)


def person_is_active(person: Person) -> bool:
    return str(person.status or "") == PEOPLE_STATUS_ACTIVE


def assert_person_active_for_ordinary_use(person: Person) -> None:
    """Raise ValueError when person is not ACTIVE (callers map to HTTP 409).

    New operational assignments require ACTIVE. SUSPENDED and DISABLED are rejected.
    Login LOCKED remains a separate account concern.
    """
    if not person_is_active(person):
        raise ValueError("person_not_active")


async def set_person_status(
    db: AsyncSession,
    *,
    person: Person,
    new_status: str,
    reason: str | None,
) -> dict[str, Any]:
    """Apply ACTIVE/SUSPENDED/DISABLED transition; return audit changed snapshot."""
    if new_status not in PEOPLE_STATUSES:
        raise ValueError("invalid_people_status")
    old = str(person.status or PEOPLE_STATUS_ACTIVE)
    if old == new_status:
        return {}
    person.status = new_status
    changed: dict[str, Any] = {
        "status": {"before": old, "after": new_status},
    }
    if reason is not None:
        changed["reason"] = {"before": None, "after": reason}
    return changed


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


def intake_for_directory_promotion(app: PersonApplication) -> dict[str, Any]:
    """Prefer submitted snapshot; fall back to live intake. Onboarding rows are not mutated."""
    snap = getattr(app, "intake_submitted_snapshot", None)
    if isinstance(snap, dict) and snap:
        return dict(snap)
    return dict(app.intake_payload or {})


def _coerce_optional_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    return None


def _clean_person_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _digits_only(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())


_US_STATES = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
        "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
        "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
        "WI", "WY", "DC",
    }
)
_CA_PROVINCES = frozenset(
    {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
)


def derive_license_issuing_country_from_intake(intake: dict[str, Any]) -> str | None:
    explicit = _clean_person_text(intake.get("license_issuing_country")) or _clean_person_text(
        intake.get("issuing_country")
    )
    if explicit:
        return explicit[:10]
    region = _clean_person_text(intake.get("license_region")) or _clean_person_text(
        intake.get("license_state")
    )
    if not region:
        return None
    code = region.strip().upper()
    if code in _US_STATES:
        return "US"
    if code in _CA_PROVINCES:
        return "CA"
    return None


def _infer_tax_id_type(
    *,
    explicit: str | None,
    country: str | None,
    used_sin: bool,
) -> str | None:
    if explicit:
        norm = explicit.strip().upper()
        if norm in {"SSN", "SIN"}:
            return norm
    if used_sin:
        return "SIN"
    cc = (country or "").strip().upper()
    if cc in {"CA", "CAN", "CANADA"}:
        return "SIN"
    if cc in {"US", "USA", "UNITED STATES"}:
        return "SSN"
    return None


def apply_person_tax_metadata_from_intake(
    person: Person,
    intake: dict[str, Any],
    *,
    app: PersonApplication | None = None,
    fallback_country: str | None = None,
) -> None:
    """Copy tax display metadata from intake JSON onto ``people`` when not already on person."""
    if person.tax_id_encrypted is not None:
        return
    if app is not None:
        if getattr(app, "tax_id_last4", None):
            person.tax_id_last4 = app.tax_id_last4
        if getattr(app, "tax_id_type", None):
            person.tax_id_type = app.tax_id_type
        if getattr(app, "tax_id_country", None):
            person.tax_id_country = app.tax_id_country

    raw_type = _clean_person_text(intake.get("tax_id_type")) or (
        person.tax_id_type if person.tax_id_type else None
    )
    raw_country = _clean_person_text(intake.get("tax_id_country")) or _clean_person_text(
        intake.get("country")
    )
    if not raw_country:
        raw_country = _clean_person_text(fallback_country)
    if not raw_country and person.tax_id_country:
        raw_country = person.tax_id_country

    last4 = _clean_person_text(intake.get("tax_id_last4"))
    if last4:
        digits = _digits_only(last4)
        if len(digits) >= 4 and not person.tax_id_last4:
            person.tax_id_last4 = digits[-4:]

    used_sin = (person.tax_id_type or raw_type or "").upper() == "SIN"
    tax_type = _infer_tax_id_type(explicit=raw_type, country=raw_country, used_sin=used_sin)
    if tax_type and not person.tax_id_type:
        person.tax_id_type = tax_type
    if raw_country and not person.tax_id_country:
        person.tax_id_country = raw_country[:10]


def apply_person_directory_fields_from_application(
    person: Person,
    app: PersonApplication,
    *,
    people_fields_base: dict[str, Any],
) -> None:
    """Copy scalar onboarding facts onto ``people`` (onboarding JSON/columns unchanged)."""
    intake = intake_for_directory_promotion(app)
    for field_name, value in people_fields_base.items():
        if value is not None and hasattr(person, field_name):
            setattr(person, field_name, value)

    optional_strings = {
        "middle_name": _clean_person_text(intake.get("middle_name")),
        "sex": _clean_person_text(intake.get("sex")),
        "height": _clean_person_text(intake.get("height")),
        "mobile_phone": _clean_person_text(intake.get("mobile_phone"))
        or _clean_person_text(intake.get("phone")),
        "home_phone": _clean_person_text(intake.get("home_phone")),
        "work_phone": _clean_person_text(intake.get("work_phone")),
        "phone": _clean_person_text(intake.get("whatsapp_phone")),
        "nationality": _clean_person_text(intake.get("nationality")),
        "emergency_contact_name": _clean_person_text(intake.get("emergency_contact_name")),
        "emergency_contact_relationship": _clean_person_text(
            intake.get("emergency_contact_relationship")
        ),
        "emergency_contact_phone": _clean_person_text(intake.get("emergency_contact_phone")),
        "years_experience": _clean_person_text(intake.get("years_experience")),
        "total_miles": _clean_person_text(intake.get("total_miles")),
        "equipment_types": _clean_person_text(intake.get("equipment_types")),
        "accidents_last_3_years": _clean_person_text(intake.get("accidents_last_3_years")),
        "violations_last_3_years": _clean_person_text(intake.get("violations_last_3_years")),
        "employment_relationship_type": _clean_person_text(intake.get("employment_relationship_type"))
        or _clean_person_text(intake.get("employment_type")),
        "driver_operating_subtype": _clean_person_text(intake.get("driver_operating_subtype")),
        "team_role_type": _clean_person_text(intake.get("team_role_type")),
        "equipment_contribution_type": _clean_person_text(intake.get("equipment_contribution_type")),
    }
    for field_name, value in optional_strings.items():
        if value is not None and hasattr(person, field_name):
            setattr(person, field_name, value)

    for field_name, raw in (
        ("date_of_birth", intake.get("date_of_birth")),
        ("hire_date", intake.get("hire_date")),
        ("termination_date", intake.get("termination_date")),
    ):
        parsed = _coerce_optional_date(raw)
        if parsed is not None and hasattr(person, field_name):
            setattr(person, field_name, parsed)

    from app.schemas.people_workspace import (
        PeopleEmploymentHistoryEntry,
        PeoplePersonalReferenceEntry,
        normalize_employment_history_for_storage,
        normalize_personal_references_for_storage,
    )

    jobs = intake.get("jobs")
    if isinstance(jobs, list) and jobs:
        parsed_jobs = [
            PeopleEmploymentHistoryEntry.model_validate(row) for row in jobs if isinstance(row, dict)
        ]
        person.employment_history = normalize_employment_history_for_storage(parsed_jobs)
    refs = intake.get("refs")
    if isinstance(refs, list) and refs:
        parsed_refs = [
            PeoplePersonalReferenceEntry.model_validate(row) for row in refs if isinstance(row, dict)
        ]
        person.personal_references = normalize_personal_references_for_storage(parsed_refs)

    for bool_field, intake_key in (
        ("is_team_driver", "is_team_driver"),
        ("provides_own_truck", "provides_own_truck"),
        ("provides_own_trailer", "provides_own_trailer"),
        ("insurance_commercial_approved", "insurance_commercial_approved"),
        ("agree_info_accurate", "agree_info_accurate"),
        ("agree_background_check", "agree_background_check"),
        ("agree_dot_compliance", "agree_dot_compliance"),
    ):
        raw = intake.get(intake_key)
        if raw is None:
            continue
        if isinstance(raw, bool):
            setattr(person, bool_field, raw)
        elif isinstance(raw, str) and raw.strip().lower() in {"true", "1", "yes"}:
            setattr(person, bool_field, True)
        elif isinstance(raw, str) and raw.strip().lower() in {"false", "0", "no"}:
            setattr(person, bool_field, False)

    if (
        person.agree_info_accurate
        and person.agree_background_check
        and person.agree_dot_compliance
        and app.submitted_at is not None
    ):
        person.application_compliance_acknowledged_at = app.submitted_at

    apply_person_tax_metadata_from_intake(
        person,
        intake,
        app=app,
        fallback_country=intake_payload_scalar(intake, "address_country")
        or _clean_person_text(person.country),
    )


def promote_person_directory_from_application(
    person: Person,
    app: PersonApplication,
    *,
    people_fields_base: dict[str, Any],
) -> None:
    """Copy scalars + jobs/refs JSON onto ``people`` on first approve only.

    Caller must gate with ``person_already_linked_before_materialization`` — re-approve must not clobber
    People workspace edits (People SoT 3735bea).
    """
    from app.services.person_application_tax_pii import transfer_application_tax_to_person_on_approve

    apply_person_directory_fields_from_application(person, app, people_fields_base=people_fields_base)
    transfer_application_tax_to_person_on_approve(
        person,
        app,
        intake=dict(app.intake_payload or {}) if isinstance(app.intake_payload, dict) else {},
    )


ONBOARDING_INTAKE_DOCUMENT_TYPES: frozenset[str] = frozenset(
    {
        "dot_medical",
        "mvr",
        "drug_test",
        "psp_report",
        "ss_card",
        "employment_verification",
        "certificates",
        "void_cheque",
    }
)

ONBOARDING_INTAKE_LICENSE_FILE_KEYS: frozenset[str] = frozenset({"CDL_FRONT", "CDL_BACK"})


def _patch_intake_file_meta(meta: dict, *, storage_key: str, module: str, original_filename: str | None) -> dict:
    out = dict(meta)
    out["storage_key"] = storage_key
    out["storage_module"] = module
    if original_filename:
        out["original_filename"] = original_filename
    if out.get("file_id"):
        out["file_id"] = storage_key
    if out.get("enh_file_id") is not None:
        out["enh_file_id"] = storage_key
    return out


def _license_people_copy_source(files: dict, side: str) -> tuple[str, dict] | None:
    """Applicant-confirmed processed JPEG only (same key for application folder and People copy)."""
    slot = files.get(side)
    if not isinstance(slot, dict):
        return None
    if slot.get("dl_user_confirmed") is not True or slot.get("dl_preprocess_status") != "PROCESSED":
        return None
    values = [slot.get(f) for f in ("storage_key", "file_id", "enh_file_id")]
    if not all(isinstance(k, str) and k.strip() for k in values):
        return None
    distinct = {k.strip() for k in values}
    return (next(iter(distinct)), slot) if len(distinct) == 1 else None

def _sync_intake_applicant_dl_modules(intake_mut: dict, *, module: str = "applicant_dl") -> None:
    files = intake_mut.get("files")
    if not isinstance(files, dict):
        return
    for meta in files.values():
        if isinstance(meta, dict) and (meta.get("storage_key") or meta.get("file_id")):
            meta["storage_module"] = module


def _review_status_from_intake_slot(slot: dict) -> tuple[str, datetime | None, int | None]:
    from app.models.people_document import (
        REVIEW_STATUS_ACCEPTED,
        REVIEW_STATUS_REJECTED,
        REVIEW_STATUS_UPLOADED,
    )

    if slot.get("dl_user_confirmed") is True:
        review_status = REVIEW_STATUS_ACCEPTED
        reviewed_at = datetime.now(timezone.utc)
        reviewed_by = None
        return review_status, reviewed_at, reviewed_by

    workflow = str(slot.get("workflow_status") or "").lower()
    if workflow == "accepted" or slot.get("accepted_at"):
        review_status = REVIEW_STATUS_ACCEPTED
    elif workflow in {"requested", "rejected"}:
        review_status = REVIEW_STATUS_REJECTED
    else:
        review_status = REVIEW_STATUS_UPLOADED

    reviewed_at: datetime | None = None
    reviewed_by: int | None = None
    if review_status == REVIEW_STATUS_ACCEPTED:
        accepted_at = slot.get("accepted_at")
        if isinstance(accepted_at, str):
            try:
                reviewed_at = datetime.fromisoformat(accepted_at.replace("Z", "+00:00"))
            except ValueError:
                reviewed_at = datetime.now(timezone.utc)
        if slot.get("accepted_by_member_id") is not None:
            try:
                reviewed_by = int(slot["accepted_by_member_id"])
            except (TypeError, ValueError):
                reviewed_by = None
    return review_status, reviewed_at, reviewed_by


async def reconcile_people_documents_accepted_from_approved_applications(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
) -> int:
    """Backfill: hire-packet rows from APPROVED applications should not re-prompt Mark accepted on People."""
    from app.models.people_document import (
        PeopleDocument,
        REVIEW_STATUS_ACCEPTED,
        REVIEW_STATUS_UPLOADED,
    )
    from app.models.person_application import PersonApplication

    rows = (
        await db.scalars(
            select(PeopleDocument)
            .join(
                PersonApplication,
                (PersonApplication.id == PeopleDocument.source_application_id)
                & (PersonApplication.tenant_id == PeopleDocument.tenant_id),
            )
            .where(
                PeopleDocument.tenant_id == tenant_id,
                PeopleDocument.person_id == int(person_id),
                PeopleDocument.review_status == REVIEW_STATUS_UPLOADED,
                PeopleDocument.is_active.is_(True),
                PersonApplication.status == "APPROVED",
            )
        )
    ).all()
    if not rows:
        return 0
    now = datetime.now(timezone.utc)
    for doc in rows:
        doc.review_status = REVIEW_STATUS_ACCEPTED
        if doc.reviewed_at is None:
            doc.reviewed_at = now
    await db.flush()
    return len(rows)


async def promote_people_documents_from_application(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_slug: str,
    person: Person,
    app: PersonApplication,
    actor_user_id: int,
) -> dict[str, Any]:
    """Copy intake document slots and licence scans onto ``people_documents`` (first approve only).

    If any required storage object is missing or copy fails, raises ``OnboardingDocumentPromotionError``.
    """
    from app.core.storage import (
        StorageKeyError,
        applicant_blob_exists,
        copy_storage_blob_to_person_document,
        promote_applicant_blob_to_durable,
    )

    from app.models.people_document import PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile

    intake = dict(app.intake_payload or {})
    documents = intake.get("documents") or {}
    files = intake.get("files") or {}
    if not isinstance(documents, dict):
        documents = {}
    if not isinstance(files, dict):
        files = {}

    def _slot_storage_key(slot: dict) -> str | None:
        raw = slot.get("storage_key") or slot.get("file_id")
        if not raw or not str(raw).strip():
            return None
        return str(raw).strip()

    storage_promote_slots: list[tuple[str, dict, str]] = []
    people_doc_slots: list[tuple[str, dict, str]] = []
    preflight_failures: list[dict[str, str]] = []

    for doc_type in sorted(ONBOARDING_INTAKE_DOCUMENT_TYPES):
        slot = documents.get(doc_type)
        if isinstance(slot, dict):
            storage_promote_slots.append((doc_type, slot, "applicant_docs"))
            people_doc_slots.append((doc_type, slot, "applicant_docs"))

    for side in sorted(ONBOARDING_INTAKE_LICENSE_FILE_KEYS):
        copy_src = _license_people_copy_source(files, side)
        if copy_src is None:
            if str(getattr(app, "application_type", "DRIVER") or "DRIVER").strip().upper() == "DRIVER":
                preflight_failures.append(
                    {"doc_type": side, "reason": "license_not_confirmed", "filename": side}
                )
            continue
        key, slot_meta = copy_src
        slot_norm = {
            **dict(slot_meta),
            "storage_key": key,
            "file_id": key,
            "enh_file_id": key,
        }
        storage_promote_slots.append((side, slot_norm, "applicant_dl"))
        people_doc_slots.append((side, dict(slot_norm), "applicant_dl"))

    created_ids: list[int] = []
    people_storage_by_doc_type: dict[str, dict[str, str]] = {}
    application_storage_by_doc_type: dict[str, dict[str, str]] = {}
    staging_cleanup: list[tuple[str, str, str | None]] = []

    intake_mut = copy.deepcopy(intake)

    unique_promote: dict[tuple[str, str], tuple[str, dict, str]] = {}
    for doc_type, slot, source_module in storage_promote_slots:
        sk = _slot_storage_key(slot)
        if not sk:
            continue
        unique_promote[(sk, source_module)] = (doc_type, slot, source_module)

    for doc_type, slot, source_module in unique_promote.values():
        storage_key = _slot_storage_key(slot)
        if not storage_key:
            continue

        if not applicant_blob_exists(storage_key, source_module, tenant_slug):
            label = slot.get("original_filename") if isinstance(slot.get("original_filename"), str) else doc_type
            preflight_failures.append(
                {
                    "doc_type": doc_type,
                    "reason": "storage_missing",
                    "storage_key": storage_key,
                    "filename": str(label),
                }
            )

    if preflight_failures:
        raise OnboardingDocumentPromotionError(preflight_failures)

    for doc_type, slot, source_module in unique_promote.values():
        storage_key = _slot_storage_key(slot)
        if not storage_key:
            continue
        filename_hint = str(slot.get("original_filename") or f"{doc_type}.pdf")
        try:
            durable_app = await promote_applicant_blob_to_durable(
                storage_key=storage_key,
                module=source_module,
                tenant_slug=tenant_slug,
                filename_hint=filename_hint,
                content_type=slot.get("content_type") if isinstance(slot.get("content_type"), str) else None,
            )
        except (FileNotFoundError, OSError, StorageKeyError) as exc:
            label = slot.get("original_filename") if isinstance(slot.get("original_filename"), str) else doc_type
            raise OnboardingDocumentPromotionError(
                [
                    {
                        "doc_type": doc_type,
                        "reason": "application_folder_promote_failed",
                        "storage_key": storage_key,
                        "filename": str(label),
                        "detail": type(exc).__name__,
                    }
                ]
            ) from exc

        application_storage_by_doc_type[f"{doc_type}:{storage_key}"] = {
            "storage_key": durable_app.storage_key,
            "storage_module": source_module,
            "original_filename": durable_app.original_filename or filename_hint,
        }
        staging_cleanup.append((storage_key, source_module, tenant_slug))

    _sync_intake_applicant_dl_modules(intake_mut)
    app.intake_payload = intake_mut

    for doc_type, slot, source_module in people_doc_slots:
        if doc_type in ONBOARDING_INTAKE_LICENSE_FILE_KEYS:
            copy_src = _license_people_copy_source(intake_mut.get("files") or {}, doc_type)
            if not copy_src:
                continue
            storage_key, slot = copy_src
        else:
            storage_key = _slot_storage_key(slot)
            if not storage_key:
                continue

        existing = await db.scalar(
            select(PeopleDocument.id).where(
                PeopleDocument.tenant_id == tenant_id,
                PeopleDocument.person_id == int(person.id),
                PeopleDocument.source_application_id == int(app.id),
                PeopleDocument.doc_type == doc_type,
            )
        )
        if existing is not None:
            existing_file = await db.scalar(
                select(PeopleDocumentFile.storage_key).where(
                    PeopleDocumentFile.people_document_id == int(existing),
                    PeopleDocumentFile.tenant_id == tenant_id,
                    PeopleDocumentFile.is_active.is_(True),
                ).limit(1)
            )
            if existing_file:
                people_storage_by_doc_type[doc_type] = {
                    "storage_key": str(existing_file),
                    "storage_module": "people_docs",
                }
            continue

        from app.models.people_document import REVIEW_STATUS_ACCEPTED

        review_status, reviewed_at, reviewed_by = _review_status_from_intake_slot(slot)
        if review_status == REVIEW_STATUS_ACCEPTED:
            if reviewed_by is None:
                reviewed_by = actor_user_id
            if reviewed_at is None:
                reviewed_at = datetime.now(timezone.utc)
        elif review_status == REVIEW_STATUS_UPLOADED:
            # First approve copies the hire packet; admin already reviewed on the application.
            review_status = REVIEW_STATUS_ACCEPTED
            reviewed_at = datetime.now(timezone.utc)
            reviewed_by = actor_user_id

        expiry: date | None = None
        if doc_type == "dot_medical":
            expiry = _coerce_optional_date(intake.get("dot_medical_card_expiry"))

        title = slot.get("original_filename") if isinstance(slot.get("original_filename"), str) else doc_type

        doc = PeopleDocument(
            tenant_id=tenant_id,
            person_id=int(person.id),
            doc_type=doc_type,
            title=title,
            expiry_date=expiry,
            status="ACTIVE",
            is_current=True,
            review_status=review_status,
            reviewed_at=reviewed_at,
            reviewed_by_user_id=reviewed_by,
            source_application_id=int(app.id),
        )
        db.add(doc)
        await db.flush()

        filename_hint = str(slot.get("original_filename") or f"{doc_type}.pdf")
        try:
            stored = await copy_storage_blob_to_person_document(
                tenant_slug=tenant_slug,
                person_id=int(person.id),
                document_id=int(doc.id),
                source_storage_key=storage_key,
                source_module=source_module,
                filename_hint=filename_hint,
                content_type=None,
            )
        except (FileNotFoundError, OSError, StorageKeyError, KeyError) as exc:
            await db.delete(doc)
            await db.flush()
            label = slot.get("original_filename") if isinstance(slot.get("original_filename"), str) else doc_type
            raise OnboardingDocumentPromotionError(
                [
                    {
                        "doc_type": doc_type,
                        "reason": "copy_failed",
                        "storage_key": storage_key,
                        "filename": str(label),
                        "detail": type(exc).__name__,
                    }
                ]
            ) from exc

        db.add(
            PeopleDocumentFile(
                tenant_id=tenant_id,
                people_document_id=int(doc.id),
                storage_key=stored.storage_key,
                original_filename=stored.original_filename,
                content_type=stored.content_type,
                file_size_bytes=stored.file_size_bytes,
                sha256=stored.sha256,
                is_active=True,
            )
        )
        created_ids.append(int(doc.id))
        people_storage_by_doc_type[doc_type] = {
            "storage_key": stored.storage_key,
            "storage_module": "people_docs",
            "original_filename": stored.original_filename,
        }

    if created_ids:
        changed: dict[str, Any] = {
            "onboarding_documents_promoted": {"before": None, "after": created_ids},
        }
        await write_people_patch_audit(
            db,
            tenant_id=tenant_id,
            person_id=int(person.id),
            actor_user_id=actor_user_id,
            changed=changed,
            ip=None,
            user_agent=None,
            action="people_onboarding_documents_promoted",
            required=True,
        )
    return {
        "created_ids": created_ids,
        "people_storage_by_doc_type": people_storage_by_doc_type,
        "application_storage_by_doc_type": application_storage_by_doc_type,
        "staging_cleanup": staging_cleanup,
    }


def _apply_people_storage_to_intake_snapshot(
    intake: dict[str, Any],
    people_storage_by_doc_type: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """Return intake copy with document slots pointing at People storage keys."""
    out = copy.deepcopy(intake)
    documents = out.get("documents")
    if isinstance(documents, dict):
        for doc_type, loc in people_storage_by_doc_type.items():
            if doc_type in ONBOARDING_INTAKE_LICENSE_FILE_KEYS:
                continue
            slot = documents.get(doc_type)
            if not isinstance(slot, dict):
                slot = {}
            slot = dict(slot)
            slot["storage_key"] = loc.get("storage_key")
            slot["storage_module"] = loc.get("storage_module", "people_docs")
            if loc.get("original_filename"):
                slot["original_filename"] = loc["original_filename"]
            documents[doc_type] = slot
        out["documents"] = documents
    files = out.get("files")
    if isinstance(files, dict):
        for side, loc in people_storage_by_doc_type.items():
            if side not in ONBOARDING_INTAKE_LICENSE_FILE_KEYS:
                continue
            slot = files.get(side)
            if not isinstance(slot, dict):
                slot = {}
            slot = dict(slot)
            slot["storage_key"] = loc.get("storage_key")
            slot["storage_module"] = loc.get("storage_module", "people_docs")
            if loc.get("original_filename"):
                slot["original_filename"] = loc["original_filename"]
            files[side] = slot
        out["files"] = files
    return out


def build_people_hire_packet_json(
    app: PersonApplication,
    person: Person,
    *,
    people_storage_by_doc_type: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Frozen application snapshot for ``people_hire_packets.packet`` (no full tax id).

    Document slots reference the **application folder** (``applicant_*`` keys on durable storage),
    not ``people_docs`` — see ``docs/platform/TENANT_DOC_STORAGE_LIFECYCLE.md`` §3.1.
    """
    _ = people_storage_by_doc_type
    intake_raw = app.intake_payload if isinstance(app.intake_payload, dict) else {}
    intake = copy.deepcopy(intake_raw)
    for key in _INTAKE_TAX_SECRET_KEYS:
        intake.pop(key, None)
    packet: dict[str, Any] = {
        "intake": intake,
        "tax_id_last4": person.tax_id_last4,
        "tax_id_type": person.tax_id_type,
        "tax_id_country": person.tax_id_country,
        "employment_history": person.employment_history,
        "personal_references": person.personal_references,
        "email": intake_payload_scalar(workflow_intake_dict(app), "email"),
        "application_type": getattr(app, "application_type", None),
        "requested_role_code": getattr(app, "requested_role_code", None),
        "employee_number": person.employee_number,
    }
    return packet


async def insert_people_hire_packet_on_approve(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
    app: PersonApplication,
    packet: dict[str, Any],
    approved_at: datetime,
    approved_by_user_id: int,
) -> PeopleHirePacket:
    """Idempotent insert — raises if another person owns the same source_application_id."""
    existing = await db.scalar(
        select(PeopleHirePacket).where(
            PeopleHirePacket.tenant_id == tenant_id,
            PeopleHirePacket.source_application_id == int(app.id),
        )
    )
    if existing is not None:
        if int(existing.person_id) != int(person.id):
            raise ValueError("hire_packet_person_mismatch")
        return existing

    row = PeopleHirePacket(
        tenant_id=tenant_id,
        person_id=int(person.id),
        source_application_id=int(app.id),
        application_type=getattr(app, "application_type", None),
        requested_role_code=getattr(app, "requested_role_code", None),
        submitted_at=getattr(app, "submitted_at", None),
        approved_at=approved_at,
        approved_by_user_id=approved_by_user_id,
        packet=packet,
    )
    db.add(row)
    await db.flush()
    return row


async def load_people_hire_packet_for_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
) -> PeopleHirePacket | None:
    return await db.scalar(
        select(PeopleHirePacket)
        .where(
            PeopleHirePacket.tenant_id == tenant_id,
            PeopleHirePacket.person_id == person_id,
        )
        .order_by(PeopleHirePacket.approved_at.desc().nullslast(), PeopleHirePacket.id.desc())
        .limit(1)
    )


async def batch_latest_hire_packets_for_people(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_ids: list[int],
) -> dict[int, PeopleHirePacket]:
    if not person_ids:
        return {}
    result = await db.scalars(
        select(PeopleHirePacket)
        .where(
            PeopleHirePacket.tenant_id == tenant_id,
            PeopleHirePacket.person_id.in_(person_ids),
        )
        .order_by(
            PeopleHirePacket.person_id.asc(),
            PeopleHirePacket.approved_at.desc().nullslast(),
            PeopleHirePacket.id.desc(),
        )
    )
    by_pid: dict[int, PeopleHirePacket] = {}
    for row in result.all():
        pid = int(row.person_id)
        if pid not in by_pid:
            by_pid[pid] = row
    return by_pid


def hire_packet_linked_application_summary(packet: PeopleHirePacket) -> LinkedPersonApplicationSummary:
    """People list hint — derived from hire packet only (not ``person_applications``)."""
    return LinkedPersonApplicationSummary(
        id=int(packet.source_application_id),
        status="APPROVED",
        setup_status=None,
        current_workflow_lane=None,
    )


def resolve_hire_packet_file(
    packet: dict[str, Any],
    file_id: str,
) -> tuple[str, str, str | None] | None:
    """Resolve storage key + module + filename from frozen packet JSON."""
    intake = packet.get("intake") if isinstance(packet.get("intake"), dict) else packet
    if not isinstance(intake, dict):
        return None

    def _file_meta_matches(meta: dict, fid: str) -> bool:
        sk = meta.get("storage_key") or meta.get("file_id")
        return sk == fid or meta.get("file_id") == fid

    files = intake.get("files") or {}
    if isinstance(files, dict):
        for meta in files.values():
            if isinstance(meta, dict) and _file_meta_matches(meta, file_id):
                sk = meta.get("storage_key") or meta.get("file_id")
                if sk:
                    mod = meta.get("storage_module") if isinstance(meta.get("storage_module"), str) else "people_docs"
                    fn = meta.get("original_filename") if isinstance(meta.get("original_filename"), str) else None
                    return str(sk), str(mod), fn
    documents = intake.get("documents") or {}
    if isinstance(documents, dict):
        for meta in documents.values():
            if isinstance(meta, dict) and _file_meta_matches(meta, file_id):
                sk = meta.get("storage_key") or meta.get("file_id")
                if sk:
                    mod = meta.get("storage_module") if isinstance(meta.get("storage_module"), str) else "people_docs"
                    fn = meta.get("original_filename") if isinstance(meta.get("original_filename"), str) else None
                    return str(sk), str(mod), fn
    return None


def _people_document_upload_token_sha256(raw: str) -> str:
    import hashlib

    return hashlib.sha256(raw.strip().encode("utf-8")).hexdigest()


async def people_document_has_active_file(
    db: AsyncSession,
    *,
    tenant_id: int,
    document_id: int,
) -> bool:
    from app.models.people_document_file import PeopleDocumentFile

    row = await db.scalar(
        select(PeopleDocumentFile.id)
        .where(
            PeopleDocumentFile.tenant_id == tenant_id,
            PeopleDocumentFile.people_document_id == document_id,
            PeopleDocumentFile.is_active.is_(True),
        )
        .limit(1)
    )
    return row is not None


def mark_people_document_uploaded_pending_review(doc: PeopleDocument) -> None:
    """After upload: awaiting HR review — ``is_current`` unchanged (renewal keeps prior accepted current)."""
    from app.models.people_document import REVIEW_STATUS_ACCEPTED, REVIEW_STATUS_REQUESTED, REVIEW_STATUS_UPLOADED

    if doc.review_status in {REVIEW_STATUS_REQUESTED, REVIEW_STATUS_ACCEPTED}:
        doc.review_status = REVIEW_STATUS_UPLOADED
        doc.reviewed_at = None
        doc.reviewed_by_user_id = None


def mark_employee_driver_license_on_file_after_upload(
    doc: PeopleDocument,
    *,
    reviewed_by_user_id: int | None = None,
) -> None:
    """Company person DL (not applicant queue): upload immediately becomes on-file current."""
    from app.models.people_document import REVIEW_STATUS_ACCEPTED

    if str(doc.doc_type) not in {"CDL_FRONT", "CDL_BACK"}:
        return
    doc.review_status = REVIEW_STATUS_ACCEPTED
    doc.is_current = True
    doc.reviewed_at = datetime.now(timezone.utc)
    doc.reviewed_by_user_id = reviewed_by_user_id


async def deactivate_replaced_people_document_files(
    db: AsyncSession,
    *,
    tenant_id: int,
    document_id: int,
    keep_file_id: int | None,
) -> None:
    from sqlalchemy import update

    from app.models.people_document_file import PeopleDocumentFile

    now = datetime.now(timezone.utc)
    q = (
        update(PeopleDocumentFile)
        .where(
            PeopleDocumentFile.tenant_id == tenant_id,
            PeopleDocumentFile.people_document_id == document_id,
            PeopleDocumentFile.is_active.is_(True),
        )
        .values(is_active=False, deactivated_at=now, deactivated_reason="replaced")
    )
    if keep_file_id is not None:
        q = q.where(PeopleDocumentFile.id != keep_file_id)
    await db.execute(q)


async def retire_superseded_people_dl_documents(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    doc_type: str,
    keep_document_id: int,
) -> None:
    """One active DL slot per side per person after admin replace."""
    from sqlalchemy import update

    from app.models.people_document import PeopleDocument

    if doc_type not in {"CDL_FRONT", "CDL_BACK"}:
        return
    now = datetime.now(timezone.utc)
    await db.execute(
        update(PeopleDocument)
        .where(
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.person_id == person_id,
            PeopleDocument.doc_type == doc_type,
            PeopleDocument.is_active.is_(True),
            PeopleDocument.id != keep_document_id,
        )
        .values(is_active=False, deactivated_at=now, deactivated_reason="replaced")
    )


async def promote_people_document_to_current_on_accept(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    doc_type: str,
    document_id: int,
) -> None:
    """On HR accept: this row becomes the current slot for ``doc_type``; older current rows are demoted."""
    from sqlalchemy import update

    from app.models.people_document import PeopleDocument

    await db.execute(
        update(PeopleDocument)
        .where(
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.person_id == person_id,
            PeopleDocument.doc_type == doc_type,
            PeopleDocument.is_active.is_(True),
            PeopleDocument.is_current.is_(True),
            PeopleDocument.id != document_id,
        )
        .values(is_current=False)
    )
    doc = await db.scalar(
        select(PeopleDocument).where(
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.id == document_id,
        )
    )
    if doc is None:
        return
    doc.is_current = True


async def create_people_document_request_batch(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    doc_types: list[str],
    actor_user_id: int,
    expiry_days: int,
) -> tuple[list[int], str, list[str]]:
    """Open REQUESTED rows (non-current until upload). Reuses open requests; does not revoke older links."""
    import secrets
    from datetime import timedelta

    from sqlalchemy import update

    from app.models.people_document import PeopleDocument, REVIEW_STATUS_REQUESTED
    from app.models.people_document_upload_token import PeopleDocumentUploadToken

    now = datetime.now(timezone.utc)
    created_ids: list[int] = []
    requested_types: list[str] = []

    for dt in doc_types:
        open_req = await db.scalar(
            select(PeopleDocument)
            .where(
                PeopleDocument.tenant_id == tenant_id,
                PeopleDocument.person_id == person_id,
                PeopleDocument.doc_type == dt,
                PeopleDocument.is_active.is_(True),
                PeopleDocument.review_status == REVIEW_STATUS_REQUESTED,
            )
            .order_by(PeopleDocument.id.desc())
            .limit(1)
        )
        if open_req is not None and not await people_document_has_active_file(
            db, tenant_id=tenant_id, document_id=int(open_req.id)
        ):
            open_req.notes = (open_req.notes or "") + f"\nRe-requested at {now.isoformat()}."
            created_ids.append(int(open_req.id))
            requested_types.append(dt)
            continue

        await db.execute(
            update(PeopleDocument)
            .where(
                PeopleDocument.tenant_id == tenant_id,
                PeopleDocument.person_id == person_id,
                PeopleDocument.doc_type == dt,
                PeopleDocument.is_active.is_(True),
                PeopleDocument.review_status == REVIEW_STATUS_REQUESTED,
                PeopleDocument.is_current.is_(False),
            )
            .values(is_active=False, deactivated_at=now, deactivated_reason="superseded_by_new_request")
        )

        doc = PeopleDocument(
            tenant_id=tenant_id,
            person_id=person_id,
            doc_type=dt,
            title=dt,
            status="ACTIVE",
            is_current=False,
            is_active=True,
            review_status=REVIEW_STATUS_REQUESTED,
            notes=f"Requested by HR member {actor_user_id} at {now.isoformat()}",
        )
        db.add(doc)
        await db.flush()
        created_ids.append(int(doc.id))
        requested_types.append(dt)

    raw = secrets.token_urlsafe(32)
    th = _people_document_upload_token_sha256(raw)
    db.add(
        PeopleDocumentUploadToken(
            tenant_id=tenant_id,
            person_id=person_id,
            token_hash=th,
            expires_at=now + timedelta(days=expiry_days),
            revoked_at=None,
            document_ids=created_ids,
            created_by_user_id=actor_user_id,
        )
    )
    await db.flush()

    await write_people_patch_audit(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=actor_user_id,
        changed={
            "people_documents_requested": {
                "before": None,
                "after": {
                    "document_ids": created_ids,
                    "doc_types": requested_types,
                },
            }
        },
        ip=None,
        user_agent=None,
        action="people_documents_requested",
        required=True,
    )
    return created_ids, raw, requested_types


async def resolve_people_document_upload_token(
    db: AsyncSession,
    *,
    tenant_id: int,
    raw_token: str,
) -> PeopleDocumentUploadToken:
    from app.models.people_document_upload_token import PeopleDocumentUploadToken

    th = _people_document_upload_token_sha256(raw_token)
    now = datetime.now(timezone.utc)
    row = await db.scalar(
        select(PeopleDocumentUploadToken).where(
            PeopleDocumentUploadToken.tenant_id == tenant_id,
            PeopleDocumentUploadToken.token_hash == th,
            PeopleDocumentUploadToken.revoked_at.is_(None),
            PeopleDocumentUploadToken.expires_at > now,
        )
    )
    if row is None:
        raise ValueError("invalid_or_expired_token")
    return row
