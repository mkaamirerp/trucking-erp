"""Tenant admin People workspace: maintained `people` master data (not onboarding workflow)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.core.storage import serve_file
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.models.person_work_details import PersonWorkDetails
from app.models.platform import (
    PlatformOwnerProfile,
    PlatformTenant,
)
from app.utils.auth_identity import normalize_auth_email
from app.models.tenant_auth import TenantUser
from app.models.person import Person
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.schemas.person_work_details import PersonWorkDetailsOut, PersonWorkDetailsWrite
from app.models.person import (
    PEOPLE_STATUS_ACTIVE,
    PEOPLE_STATUS_DISABLED,
    PEOPLE_STATUS_SUSPENDED,
)
from app.schemas.people_directory import (
    PeopleAuditLogEntryOut,
    PeopleCorePatch,
    PeopleDetailOut,
    PeopleDisableRequest,
    PeopleHirePacketOut,
    PeoplePersonDocumentRequest,
    PeoplePersonDocumentRequestResponse,
    PeopleListItemOut,
    PeoplePatchResultOut,
    PeopleReactivateRequest,
    PeopleSuspendRequest,
    normalize_employment_history_for_storage,
    normalize_personal_references_for_storage,
)
from app.services.person_compensation_setup import (
    COMPENSATION_CONFLICT_DETAILS,
    apply_people_workspace_compensation_correction,
    compensation_setup_audit_diff,
    fuel_option_audit_value,
    get_person_compensation_setup as read_person_compensation_setup,
)
from app.schemas.person_employment_setup import OoFuelPricingChoice
from app.services.person_oo_fuel_pricing import get_current_oo_fuel_pricing, oo_fuel_pricing_storage_available, set_oo_fuel_pricing
from app.services.person_compensation_setup import compensation_storage_available, get_payee_id_for_person
from app.services.licence_identity import OUTCOME_BLOCKED, OUTCOME_MANUAL, audit_summary, compare_identity
from app.services.person_credentials import (
    CREDENTIAL_PATCH_KEYS,
    LicenceRuleError,
    country_from_licence_region,
    driving_authorization,
    record_temporary_licence,
    retire_temporary_licence,
    upsert_credentials_from_people_patch,
)
from app.services.owner_profile_sync import (
    is_owner_person,
    normalize_postal_for_country,
    sync_owner_profile_from_person,
    to_e164,
)
from app.services.people_directory.approval import assert_people_email_unique_within_tenant
from app.services.people_directory.audit import driver_role_attached_config_audit_snapshot, driver_role_attached_configuration_audit_diff, list_people_maintenance_audit_entries, write_people_patch_audit
from app.services.people_directory.documents import create_people_document_request_batch, load_people_hire_packet_for_person, resolve_hire_packet_file
from app.services.people_directory.read_models import build_people_detail_out, build_people_list_items_out, people_active_only_filter, people_search_filter, set_person_status, validate_people_core_patch_field_value, person_has_active_driver_role

router = APIRouter(
    prefix="/api/v1/people",
    tags=["people-workspace"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


def _require_admin(current_user: CurrentUser) -> None:
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")


_PEOPLE_MAINTENANCE_SAVE_FAILED = (
    "People changes could not be saved; nothing was applied."
)


async def _commit_people_maintenance(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    actor_user_id: int | None,
    changed: dict[str, Any],
    request: Request | None,
    action: str,
) -> None:
    """Required ``audit_events`` row when ``changed`` is non-empty; rollback entire transaction on failure."""
    ip = request.client.host if request and request.client else None
    ua = request.headers.get("user-agent") if request else None
    req_id = getattr(request.state, "request_id", None) if request else None
    try:
        if changed:
            await write_people_patch_audit(
                db,
                tenant_id=tenant_id,
                person_id=person_id,
                actor_user_id=actor_user_id,
                changed=changed,
                ip=ip,
                user_agent=ua,
                request_id=req_id,
                action=action,
                required=True,
            )
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_PEOPLE_MAINTENANCE_SAVE_FAILED,
        ) from None


@router.get("", response_model=list[PeopleListItemOut])
async def list_people(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
    q: str | None = Query(None, description="Search first name, last name, email, phone"),
    include_disabled: bool = Query(
        False,
        description=(
            "When true (admin only), include DISABLED people. "
            "Default lists ACTIVE and SUSPENDED."
        ),
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    _require_admin(current_user)
    stmt = select(Person).where(Person.tenant_id == tenant_id)
    if not include_disabled:
        stmt = people_active_only_filter(stmt)
    if q and q.strip():
        stmt = people_search_filter(stmt, q=q.strip())
    stmt = stmt.order_by(Person.id.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    owner_person_ids: set[int] = set()
    tenant_row = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if tenant_row and tenant_row.owner_profile_id:
        profile = await platform_db.scalar(
            select(PlatformOwnerProfile).where(PlatformOwnerProfile.id == tenant_row.owner_profile_id)
        )
        if profile:
            owner_email = profile.email_normalized
            for p in rows:
                if p.email and normalize_auth_email(p.email) == owner_email:
                    owner_person_ids.add(int(p.id))
    return await build_people_list_items_out(
        db,
        tenant_id=tenant_id,
        people=list(rows),
        owner_person_ids=owner_person_ids,
    )


@router.get("/{person_id}/compensation-setup", response_model=PersonCompensationSetupOut)
async def get_person_compensation_setup(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Read payee + current open `compensation_profiles` row for any person (same model as onboarding)."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return await read_person_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)


class PersonOoFuelPricingOut(BaseModel):
    """The owner-operator fuel option in force now (Fuel MASTER section 3.C). Empty for a company driver."""

    employment_relationship_type: str | None = None
    pricing: OoFuelPricingChoice | None = None
    effective_from: datetime | None = None


@router.get("/{person_id}/oo-fuel-pricing", response_model=PersonOoFuelPricingOut)
async def get_person_oo_fuel_pricing(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    out = PersonOoFuelPricingOut(employment_relationship_type=person.employment_relationship_type)
    if (person.employment_relationship_type or "") != "owner_operator" or not await compensation_storage_available(db):
        return out
    payee_id = await get_payee_id_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if payee_id is None:
        return out
    current = await get_current_oo_fuel_pricing(db, tenant_id=tenant_id, payee_id=payee_id)
    if current is not None:
        out.pricing, out.effective_from = current
    return out


@router.put("/{person_id}/oo-fuel-pricing", response_model=PersonOoFuelPricingOut)
async def put_person_oo_fuel_pricing(
    person_id: int,
    body: OoFuelPricingChoice,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Change an owner-operator's fuel option from now on. Effective-dated: the old rule is closed, never rewritten."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if (person.employment_relationship_type or "") != "owner_operator":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only an owner-operator has a fuel option.")
    if not await compensation_storage_available(db) or not await oo_fuel_pricing_storage_available(db):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=COMPENSATION_CONFLICT_DETAILS["compensation_storage_unavailable"])
    payee_id = await get_payee_id_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if payee_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Save compensation first; the fuel option belongs to the payee.")
    before = await get_current_oo_fuel_pricing(db, tenant_id=tenant_id, payee_id=payee_id)
    try:
        changed_now = await set_oo_fuel_pricing(
            db, tenant_id=tenant_id, payee_id=payee_id, choice=body, actor=str(current_user.member_id)
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    changed: dict[str, Any] = {}
    if changed_now:
        changed = {"oo_fuel_pricing": {"before": fuel_option_audit_value(before[0] if before else None), "after": fuel_option_audit_value(body)}}
    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action="people_oo_fuel_pricing_patch",
    )
    return await get_person_oo_fuel_pricing(person_id, tenant_id=tenant_id, current_user=current_user, db=db)


@router.patch("/{person_id}/compensation-setup", response_model=PeoplePatchResultOut)
async def patch_person_compensation_setup(
    person_id: int,
    body: PersonCompensationSetupWrite,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Correct compensation on `payees` + open `compensation_profiles` for this person (any job role)."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    before = await read_person_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)
    try:
        await apply_people_workspace_compensation_correction(
            db, tenant_id=tenant_id, person_id=person_id, payload=body
        )
    except ValueError as exc:
        code = str(exc)
        if code == "payee_not_found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payee not found") from exc
        if code in COMPENSATION_CONFLICT_DETAILS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=COMPENSATION_CONFLICT_DETAILS[code]
            ) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code) from exc

    after = await read_person_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)
    changed = compensation_setup_audit_diff(before, after)
    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action="people_compensation_patch",
    )
    await db.refresh(person)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])


@router.get(
    "/{person_id}/driver-role-configuration",
    response_model=PersonWorkDetailsOut | None,
)
async def get_person_driver_role_configuration(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """People-first read for role-attached driver configuration row (`person_work_details`); null if none yet."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    row = await db.scalar(
        select(PersonWorkDetails).where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person_id,
        )
    )
    return row


@router.patch("/{person_id}/driver-role-configuration", response_model=PeoplePatchResultOut)
async def patch_person_driver_role_configuration(
    person_id: int,
    body: PersonWorkDetailsWrite,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    People workspace: upsert role-attached driver configuration on `person_work_details`.

    Concrete table today: person work details table (not onboarding-specific; workflow remains separate).
    Requires an active DRIVER role on the person.
    """
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if not await person_has_active_driver_role(db, tenant_id=tenant_id, person_id=person_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Role-attached driver configuration requires an active DRIVER role on this person. "
                "Assign or activate the role, then edit here."
            ),
        )

    row = await db.scalar(
        select(PersonWorkDetails)
        .where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person_id,
        )
        .with_for_update()
    )
    before_snap = driver_role_attached_config_audit_snapshot(row)
    data = body.model_dump()
    if row is None:
        row = PersonWorkDetails(
            tenant_id=tenant_id,
            person_id=person_id,
            **data,
        )
        db.add(row)
    else:
        for k, v in data.items():
            setattr(row, k, v)
    await db.flush()
    await db.refresh(row)
    after_snap = driver_role_attached_config_audit_snapshot(row)
    assert after_snap is not None
    changed = driver_role_attached_configuration_audit_diff(before_snap, after_snap)
    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action="people_driver_role_configuration_patch",
    )
    await db.refresh(person)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])


@router.get("/{person_id}/audit-log", response_model=list[PeopleAuditLogEntryOut])
async def list_person_maintenance_audit_log(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Read-only history of People workspace corrections (tenant audit log subset)."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    rows = await list_people_maintenance_audit_entries(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        limit=limit,
        offset=offset,
    )
    member_ids = [int(r.actor_user_id) for r in rows if r.actor_user_id is not None]
    emails: dict[int, str] = {}
    if member_ids:
        # actors are tenant_users ids; emails come from the company database
        res = await db.execute(
            select(TenantUser.id, TenantUser.email_norm).where(
                TenantUser.tenant_id == tenant_id, TenantUser.id.in_(member_ids)
            )
        )
        emails = {int(i): str(em) for i, em in res.all()}

    out: list[PeopleAuditLogEntryOut] = []
    for r in rows:
        dj = r.details_json if isinstance(r.details_json, dict) else {}
        raw_keys = dj.get("changed_keys")
        if isinstance(raw_keys, list):
            changed_keys = [str(x) for x in raw_keys]
        else:
            changed_keys = []
        snap = dj.get("snapshot")
        snapshot = snap if isinstance(snap, dict) else {}
        aid = int(r.actor_user_id) if r.actor_user_id is not None else None
        out.append(
            PeopleAuditLogEntryOut(
                id=int(r.id),
                action=str(r.action),
                created_at=r.created_at,
                actor_user_id=aid,
                actor_email=emails.get(aid) if aid is not None else None,
                ip=r.ip,
                user_agent=r.user_agent,
                changed_keys=changed_keys,
                snapshot=snapshot,
            )
        )
    return out


@router.get("/{person_id}", response_model=PeopleDetailOut)
async def get_person_detail(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Admin detail lookup — ACTIVE, SUSPENDED, or DISABLED by id."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id)
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return await build_people_detail_out(db, tenant_id=tenant_id, person=person)


@router.get("/{person_id}/hire-packets", response_model=list[PeopleHirePacketOut])
async def list_person_hire_packets(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Read-only hire packets for this person (`people_hire_packets` only)."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    packet = await load_people_hire_packet_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if packet is None:
        return []
    return [
        PeopleHirePacketOut(
            id=int(packet.id),
            source_application_id=int(packet.source_application_id),
            application_type=packet.application_type,
            requested_role_code=packet.requested_role_code,
            submitted_at=packet.submitted_at,
            approved_at=packet.approved_at,
            approved_by_user_id=packet.approved_by_user_id,
            packet=dict(packet.packet or {}),
            locked=True,
        )
    ]


@router.get("/{person_id}/hire-packets/file")
async def get_person_hire_packet_file(
    person_id: int,
    file_id: str = Query(..., description="Storage key from hire packet JSON"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Serve a file referenced by the frozen hire packet (People storage)."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    packet = await load_people_hire_packet_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if packet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No hire packet for this person")
    resolved = resolve_hire_packet_file(dict(packet.packet or {}), file_id)
    if not resolved:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this hire packet")
    storage_key, module, filename = resolved
    return serve_file(storage_key, module, tenant_slug, filename)


@router.post(
    "/{person_id}/request-documents",
    response_model=PeoplePersonDocumentRequestResponse,
)
def _public_request_base_url(request: Request) -> str:
    forwarded_proto = request.headers.get("x-forwarded-proto")
    scheme = forwarded_proto.split(",")[0].strip() if forwarded_proto else request.url.scheme
    host_header = request.headers.get("x-forwarded-host") or request.headers.get("host")
    host = host_header.split(",")[0].strip() if host_header else request.url.netloc
    return f"{scheme}://{host}".rstrip("/")


async def request_person_documents_from_people(
    person_id: int,
    payload: PeoplePersonDocumentRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """HR requests documents for an approved person — ``people_documents`` + People upload link only."""
    from app.services.people_directory.documents import ONBOARDING_INTAKE_DOCUMENT_TYPES
    from app.utils.email import send_onboarding_document_request_email

    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    allowed = set(ONBOARDING_INTAKE_DOCUMENT_TYPES)
    for dt in payload.doc_types:
        if dt not in allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown document type: {dt}")

    tenant_cfg = await platform_db.get(PlatformTenant, int(tenant_id))
    expiry_days = int(getattr(tenant_cfg, "doc_request_link_expiry_days", None) or 21)

    doc_ids, raw_token, _types = await create_people_document_request_batch(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        doc_types=payload.doc_types,
        actor_user_id=current_user.member_id,
        expiry_days=expiry_days,
    )
    await db.commit()

    base = _public_request_base_url(request)
    upload_link = f"{base}/people-document-upload?token={raw_token}"

    to_email = (person.email or "").strip()
    email_sent = False
    email_error: str | None = None
    if to_email:
        body = payload.body.strip()
        if upload_link not in body:
            body = f"{body.rstrip()}\n\n---\nUpload requested documents here (secure link):\n{upload_link}\n"
        try:
            await send_onboarding_document_request_email(
                to=to_email, subject=payload.subject, body=body
            )
            email_sent = True
        except Exception:
            email_error = "Could not send email. Verify SMTP is configured."

    return PeoplePersonDocumentRequestResponse(
        documents_touched=doc_ids,
        upload_link=upload_link,
        email_sent=email_sent,
        email_error=email_error,
    )


async def _apply_lifecycle_status(
    *,
    db: AsyncSession,
    person: Person,
    tenant_id: int,
    current_user: CurrentUser,
    request: Request,
    new_status: str,
    reason: str | None,
    action: str,
) -> PeoplePatchResultOut:
    """Status change + mandatory audit_events write in one transaction."""
    changed = await set_person_status(
        db, person=person, new_status=new_status, reason=reason
    )
    if not changed:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=int(person.id),
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action=action,
    )
    await db.refresh(person)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])


@router.post("/{person_id}/suspend", response_model=PeoplePatchResultOut)
async def suspend_person(
    person_id: int,
    payload: PeopleSuspendRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """ACTIVE → SUSPENDED. Temporary operational hold; remains visible in People."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person_id)
        .with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if str(person.status) == PEOPLE_STATUS_DISABLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="DISABLED people must be reactivated before suspend",
        )
    if str(person.status) == PEOPLE_STATUS_SUSPENDED:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])
    return await _apply_lifecycle_status(
        db=db,
        person=person,
        tenant_id=tenant_id,
        current_user=current_user,
        request=request,
        new_status=PEOPLE_STATUS_SUSPENDED,
        reason=payload.reason,
        action="people_suspend",
    )


@router.post("/{person_id}/disable", response_model=PeoplePatchResultOut)
async def disable_person(
    person_id: int,
    payload: PeopleDisableRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """ACTIVE|SUSPENDED → DISABLED. Retains the person; no hard delete."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person_id)
        .with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if str(person.status) == PEOPLE_STATUS_DISABLED:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])
    return await _apply_lifecycle_status(
        db=db,
        person=person,
        tenant_id=tenant_id,
        current_user=current_user,
        request=request,
        new_status=PEOPLE_STATUS_DISABLED,
        reason=payload.reason,
        action="people_disable",
    )


async def _replace_people_licence_image(
    db: AsyncSession, *, tenant_id: int, tenant_slug: str, person_id: int, doc_type: str, data: bytes,
    ext: str, content_type: str, actor_user_id: int | None, saved_keys: list[str],
) -> int:
    """Turn verified staged bytes into the person's current CDL_FRONT/CDL_BACK document; the previous document and its
    files are retired by the existing helper (kept as history, no longer current). Same transaction as the renewal;
    every durable file written is appended to ``saved_keys`` so a failure can remove the unreferenced copies."""
    from app.core.storage import get_durable_storage
    from app.models.people_document import REVIEW_STATUS_ACCEPTED, PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile
    from app.services.people_directory.documents import (
        mark_employee_driver_license_on_file_after_upload,
        promote_people_document_to_current_on_accept,
        retire_superseded_people_dl_documents,
    )

    doc = PeopleDocument(tenant_id=tenant_id, person_id=person_id, doc_type=doc_type, title=f"{doc_type} (renewed licence)",
                         status="ACTIVE", is_current=True, review_status=REVIEW_STATUS_ACCEPTED)
    db.add(doc)
    await db.flush()
    stored = await get_durable_storage().save_bytes(
        tenant_slug, "people_docs", "person", f"{person_id}/doc/{int(doc.id)}", data,
        filename_hint=f"{doc_type.lower()}{ext}", content_type=content_type)
    saved_keys.append(stored.storage_key)
    db.add(PeopleDocumentFile(
        people_document_id=int(doc.id), storage_key=stored.storage_key, original_filename=stored.original_filename,
        content_type=stored.content_type, file_size_bytes=stored.file_size_bytes, sha256=stored.sha256,
        is_active=True, tenant_id=tenant_id))
    await db.flush()
    mark_employee_driver_license_on_file_after_upload(doc, reviewed_by_user_id=actor_user_id)
    await promote_people_document_to_current_on_accept(
        db, tenant_id=tenant_id, person_id=person_id, doc_type=doc_type, document_id=int(doc.id))
    await retire_superseded_people_dl_documents(
        db, tenant_id=tenant_id, person_id=person_id, doc_type=doc_type, keep_document_id=int(doc.id))
    return int(doc.id)


async def _retire_licence_side_without_replacement(
    db: AsyncSession, *, tenant_id: int, person_id: int, doc_type: str
) -> list[int]:
    """A renewal that supplies only one side must not leave the OLD licence's other side shown as part of the new
    licence: the old document and its files are retired (history kept) and the side shows as missing until uploaded."""
    from datetime import timezone as _tz

    from sqlalchemy import update

    from app.models.people_document import PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile

    ids = list((await db.scalars(select(PeopleDocument.id).where(
        PeopleDocument.tenant_id == tenant_id, PeopleDocument.person_id == person_id,
        PeopleDocument.doc_type == doc_type, PeopleDocument.is_active.is_(True)))).all())
    if not ids:
        return []
    now = datetime.now(_tz.utc)
    await db.execute(update(PeopleDocument).where(PeopleDocument.id.in_(ids)).values(
        is_current=False, is_active=False, deactivated_at=now, deactivated_reason="licence_replaced_side_not_provided"))
    await db.execute(update(PeopleDocumentFile).where(PeopleDocumentFile.people_document_id.in_(ids)).values(
        is_active=False, deactivated_at=now, deactivated_reason="licence_replaced_side_not_provided"))
    return [int(i) for i in ids]


class LicenceRenewalRequest(BaseModel):
    """A NEW licence was issued: the verified values replace the current licence and at least one new image replaces the
    stored images. Not for fixing typos (use PATCH /people/{id}, which edits the licence in place)."""

    driver_license_number: str
    license_expiry: date
    license_issue_date: date
    license_region: str
    cdl_class: str
    license_issuing_country: Optional[str] = None
    endorsements: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None
    staged_front_token: Optional[str] = None  # from POST /people/{id}/licence/renewal/read
    staged_back_token: Optional[str] = None
    # Needed only when the identity could not be matched automatically (similar name, missing data, unreadable barcode):
    # the reason an authorised person checked the uploaded licence against the Person. Never overrides a clear mismatch.
    manual_identity_verification_reason: Optional[str] = None


async def _identity_gate(
    db: AsyncSession, *, tenant_id: int, person: Person, extracted: dict, reason: str | None,
    actor_user_id: int | None, request: Request | None, action_rejected: str,
) -> dict:
    """Server-side identity check against the authoritative Person using the identity the SERVER read from the licence
    (bound into the signed staging token). Returns the audit summary, or raises. A clear mismatch is recorded and refused
    with no override."""
    from datetime import timezone as _tz

    comp = compare_identity(person, extracted)
    now_iso = datetime.now(_tz.utc).isoformat()
    clean = (reason or "").strip()
    if comp["outcome"] == OUTCOME_BLOCKED:
        summary = audit_summary(comp, manual_reason=None, actor_user_id=actor_user_id, at_iso=now_iso)
        await _commit_people_maintenance(
            db, tenant_id=tenant_id, person_id=int(person.id), actor_user_id=actor_user_id,
            changed={"licence_identity_verification": {"before": None, "after": summary}}, request=request, action=action_rejected)
        raise HTTPException(status_code=409, detail={
            "code": "LICENCE_IDENTITY_MISMATCH", "identity": comp,
            "detail": "The name or date of birth on this licence does not match this person. Nothing was saved. If the person's "
                      "legal name has changed, correct their name in People first; otherwise this is another person's licence."})
    if comp["outcome"] == OUTCOME_MANUAL and len(clean) < 10:
        raise HTTPException(status_code=422, detail={
            "code": "LICENCE_IDENTITY_MANUAL_VERIFICATION_REQUIRED", "identity": comp,
            "detail": "The licence identity could not be matched automatically. Check the uploaded document against this "
                      "person and record who you checked and what you saw (at least 10 characters)."})
    return audit_summary(comp, manual_reason=clean or None, actor_user_id=actor_user_id, at_iso=now_iso)


@router.post("/{person_id}/licence/renewal/read")
async def read_person_licence_images(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    back: Optional[UploadFile] = File(None),
    front: Optional[UploadFile] = File(None),
):
    """Step 1 of a licence replacement: upload the new licence, run the existing DL parser, return the hydrated
    fields for staff to verify or correct. Writes nothing to the database."""
    from app.services import people_licence_renewal as plr

    _require_admin(current_user)
    if not await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    data: dict[str, bytes | None] = {}
    for name, up in (("back", back), ("front", front)):
        data[name] = await up.read(plr.MAX_IMAGE_BYTES + 1) if up is not None else None
    try:
        out = await plr.read_licence_images(
            tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=person_id, back=data["back"], front=data["front"])
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    out["identity"] = compare_identity(person, out.get("extracted_identity"))
    return out


class TemporaryLicenceRequest(BaseModel):
    """A temporary (paper) licence, saved from a staged upload in ONE controlled step: identity check, licence values,
    document, credential and audit commit together or not at all. Verification is recorded as the signed-in user, now."""

    licence_number: str
    issuing_region: str
    issue_date: date
    expiry_date: date
    issuing_country: Optional[str] = None
    licence_class: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None
    staged_token: str  # from POST /people/{id}/licence/temporary/stage
    manual_identity_verification_reason: Optional[str] = None


@router.get("/{person_id}/driving-authorization")
async def get_driving_authorization(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Derived driving authorization (valid / valid_temporary / expired / missing / incomplete); never stored."""
    _require_admin(current_user)
    if not await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return (await driving_authorization(db, tenant_id=tenant_id, person_id=person_id)).as_dict()


@router.get("/{person_id}/licence/history")
async def get_person_licence_history(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Every licence record with the images and audit facts that are provably linked to it; the rest is returned as
    unlinked historical evidence (never matched by guesswork)."""
    from app.services.licence_history import build_licence_history

    _require_admin(current_user)
    if not await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return await build_licence_history(db, tenant_id=tenant_id, person_id=person_id)


@router.post("/{person_id}/licence/temporary/stage")
async def stage_person_temporary_licence(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    file: UploadFile = File(...),
):
    """Step 1 for a temporary licence: stage the document (image or PDF) and compare any identity read from it with the
    Person. Writes nothing to the database."""
    from app.services import people_licence_renewal as plr

    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    try:
        out = await plr.stage_temporary_evidence(
            tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=person_id,
            data=await file.read(plr.MAX_IMAGE_BYTES + 1))
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    out["identity"] = compare_identity(person, out.get("extracted_identity"))
    return out


@router.post("/{person_id}/licence/temporary", response_model=PeoplePatchResultOut)
async def record_person_temporary_licence(
    person_id: int,
    payload: TemporaryLicenceRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Step 2: verify and record a temporary licence from a staged upload. One transaction: identity re-checked against
    the authoritative Person, the staged file promoted to the person's CDL_TEMPORARY document (the previous temporary
    document is retired, kept as history), the credential saved and the audit event written. A failure leaves the
    previous credential and documents untouched; repeating the same staged submission changes nothing."""
    from sqlalchemy import cast, String

    from app.models.people_document import REVIEW_STATUS_ACCEPTED, PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile
    from app.models.tenant_audit_event import AuditEvent
    from app.core.storage import get_durable_storage
    from app.services import people_licence_renewal as plr
    from app.services.person_credentials import CREDENTIAL_TYPE_CDL_TEMPORARY, current_credential

    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    pid = int(person.id)
    try:
        tok = plr.open_stage(payload.staged_token, tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid, side="temporary")
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session = tok["s"]
    replay = await db.scalar(select(AuditEvent.id).where(
        AuditEvent.tenant_id == tenant_id, AuditEvent.entity_type == "person", AuditEvent.entity_id == str(pid),
        AuditEvent.action == "people_temporary_licence_recorded",
        cast(AuditEvent.changed_fields["licence_temporary_session"]["after"], String) == f'"{session}"').limit(1))
    if replay is not None:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    identity_summary = await _identity_gate(
        db, tenant_id=tenant_id, person=person, extracted=tok.get("i") or {},
        reason=payload.manual_identity_verification_reason, actor_user_id=current_user.member_id, request=request,
        action_rejected="people_temporary_licence_identity_rejected")
    try:
        blob = plr.load_staged(tok, tenant_slug, evidence=True)
        ctype, ext = plr.validate_evidence_bytes(blob)
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    saved_keys: list[str] = []
    try:
        prev = await current_credential(db, tenant_id=tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY)
        prev_doc_ids = [int(i) for i in (await db.scalars(select(PeopleDocument.id).where(
            PeopleDocument.tenant_id == tenant_id, PeopleDocument.person_id == pid,
            PeopleDocument.doc_type == "CDL_TEMPORARY", PeopleDocument.is_active.is_(True)))).all()]
        doc = PeopleDocument(tenant_id=tenant_id, person_id=pid, doc_type="CDL_TEMPORARY", title="Temporary driving licence",
                             status="ACTIVE", is_current=True, review_status=REVIEW_STATUS_ACCEPTED)
        db.add(doc)
        await db.flush()
        stored = await get_durable_storage().save_bytes(
            tenant_slug, "people_docs", "person", f"{pid}/doc/{int(doc.id)}", blob,
            filename_hint=f"cdl_temporary{ext}", content_type=ctype)
        saved_keys.append(stored.storage_key)
        db.add(PeopleDocumentFile(
            people_document_id=int(doc.id), storage_key=stored.storage_key, original_filename=stored.original_filename,
            content_type=stored.content_type, file_size_bytes=stored.file_size_bytes, sha256=stored.sha256,
            is_active=True, tenant_id=tenant_id))
        await db.flush()
        try:
            changed = await record_temporary_licence(
                db, tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid,
                licence={"number": payload.licence_number, "region": payload.issuing_region,
                         "country": payload.issuing_country, "issue_date": payload.issue_date,
                         "expiry_date": payload.expiry_date, "class_": payload.licence_class,
                         "restrictions": payload.restrictions, "conditions": payload.conditions},
                verified_by_user_id=int(current_user.member_id), evidence_document_id=int(doc.id))
        except LicenceRuleError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        if prev_doc_ids:  # the previous temporary document is superseded (history), not left as a second current one
            from datetime import timezone as _tz
            from sqlalchemy import update
            now = datetime.now(_tz.utc)
            await db.execute(update(PeopleDocument).where(PeopleDocument.id.in_(prev_doc_ids)).values(
                is_current=False, is_active=False, deactivated_at=now, deactivated_reason="temporary_licence_superseded"))
            await db.execute(update(PeopleDocumentFile).where(PeopleDocumentFile.people_document_id.in_(prev_doc_ids)).values(
                is_active=False, deactivated_at=now, deactivated_reason="temporary_licence_superseded"))
        cur = await current_credential(db, tenant_id=tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY)
        changed["licence_temporary_credential_id"] = {"before": int(prev.id) if prev else None, "after": int(cur.id) if cur else None}
        changed["licence_temporary_documents"] = {"before": prev_doc_ids, "after": int(doc.id)}
        changed["licence_identity_verification"] = {"before": None, "after": identity_summary}
        changed["licence_temporary_session"] = {"before": None, "after": session}
        await _commit_people_maintenance(
            db, tenant_id=tenant_id, person_id=pid, actor_user_id=current_user.member_id,
            changed=changed, request=request, action="people_temporary_licence_recorded",
        )
    except BaseException:
        await db.rollback()
        plr.discard_staged(tenant_slug, saved_keys)
        raise
    plr.discard_staged(tenant_slug, [tok["k"]])
    await db.refresh(person)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])


@router.post("/{person_id}/licence/renew", response_model=PeoplePatchResultOut)
async def renew_person_licence(
    person_id: int,
    payload: LicenceRenewalRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Replace the current driving licence with a new one: verified values AND the new image(s), together, in one
    transaction. The only path that retires a credential row. Replaying the same renewal returns the current state and
    changes nothing. Audited as people_licence_renewed (always, even when the visible values are unchanged)."""
    from sqlalchemy import cast, String

    from app.models.tenant_audit_event import AuditEvent
    from app.services import people_licence_renewal as plr
    from app.services.person_credentials import validate_cdl_fields

    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    pid = int(person.id)
    tokens: dict[str, dict] = {}
    try:
        for side, tok in (("front", payload.staged_front_token), ("back", payload.staged_back_token)):
            if tok:
                tokens[side] = plr.open_stage(tok, tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid, side=side)
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not tokens:
        raise HTTPException(status_code=422, detail="A renewal is a new licence: read and attach at least one new licence image first.")
    sessions = {t["s"] for t in tokens.values()}
    if len(sessions) != 1:
        raise HTTPException(status_code=422, detail="The front and back images come from different uploads; read them together.")
    session = sessions.pop()
    # Replay: this upload session was already consumed by a completed renewal -> same answer, nothing written.
    replay = await db.scalar(select(AuditEvent.id).where(
        AuditEvent.tenant_id == tenant_id, AuditEvent.entity_type == "person", AuditEvent.entity_id == str(pid),
        AuditEvent.action == "people_licence_renewed",
        cast(AuditEvent.changed_fields["licence_renewal_session"]["after"], String) == f'"{session}"').limit(1))
    if replay is not None:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    identity_summary = await _identity_gate(
        db, tenant_id=tenant_id, person=person, extracted=(tokens.get("back") or {}).get("i") or {},
        reason=payload.manual_identity_verification_reason, actor_user_id=current_user.member_id, request=request,
        action_rejected="people_licence_identity_rejected")
    fields = {"driver_license_number": payload.driver_license_number, "license_region": payload.license_region,
              "license_issuing_country": payload.license_issuing_country, "license_issue_date": payload.license_issue_date,
              "license_expiry": payload.license_expiry, "cdl_class": payload.cdl_class,
              "endorsements": payload.endorsements, "restrictions": payload.restrictions, "conditions": payload.conditions}
    problems = validate_cdl_fields({**fields, "license_issuing_country": payload.license_issuing_country
                                    or country_from_licence_region(payload.license_region)})
    if problems:
        raise HTTPException(status_code=422, detail=" ".join(p.message for p in problems))
    try:
        blobs = {side: plr.load_staged(t, tenant_slug) for side, t in tokens.items()}
        formats = {side: plr.validate_image_bytes(b) for side, b in blobs.items()}
    except plr.StagingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    saved_keys: list[str] = []
    try:
        from app.models.people_document import PeopleDocument as _PD
        from app.services.person_credentials import CREDENTIAL_TYPE_CDL, current_credential

        prev_cred = await current_credential(db, tenant_id=tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL)
        prev_cred_id = int(prev_cred.id) if prev_cred is not None else None
        prev_docs = {t: [int(i) for i in (await db.scalars(select(_PD.id).where(
            _PD.tenant_id == tenant_id, _PD.person_id == pid, _PD.doc_type == t, _PD.is_active.is_(True)))).all()]
            for t in ("CDL_FRONT", "CDL_BACK")}
        try:
            changed = await upsert_credentials_from_people_patch(
                db, tenant_id=tenant_id, person_id=pid, patch=fields, renew=True)
        except LicenceRuleError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        await db.flush()
        new_cred = await current_credential(db, tenant_id=tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL)
        # Exact links for the licence history screen (which credential, which images, what it replaced).
        changed["licence_credential_id"] = {"before": prev_cred_id, "after": int(new_cred.id) if new_cred else None}
        changed["licence_replaced"] = {"before": {"credential_id": prev_cred_id, "document_ids": prev_docs}, "after": None}
        changed["licence_identity_verification"] = {"before": None, "after": identity_summary}
        for side, data in blobs.items():
            doc_type = "CDL_FRONT" if side == "front" else "CDL_BACK"
            ctype, ext = formats[side]
            new_doc = await _replace_people_licence_image(
                db, tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid, doc_type=doc_type, data=data,
                ext=ext, content_type=ctype, actor_user_id=current_user.member_id, saved_keys=saved_keys)
            changed[f"{doc_type.lower()}_image_replaced"] = {
                "before": None, "after": {"document_id": new_doc, "sha256": tokens[side]["h"]}}
        for side in plr.SIDES:
            if side not in tokens:
                retired = await _retire_licence_side_without_replacement(
                    db, tenant_id=tenant_id, person_id=pid, doc_type="CDL_FRONT" if side == "front" else "CDL_BACK")
                if retired:
                    changed[f"cdl_{side}_image_retired_not_replaced"] = {"before": retired, "after": None}
        # The temporary authorization is retired only when the replacement permanent licence itself satisfies the
        # authorization requirements (complete, issued, not expired, with its new image evidence), not merely because
        # its expiry lies in the future.
        auth_after = await driving_authorization(db, tenant_id=tenant_id, person_id=pid)
        if auth_after.source == "permanent" and await retire_temporary_licence(db, tenant_id=tenant_id, person_id=pid):
            changed["temporary_licence_retired"] = {"before": True, "after": False}
        changed["licence_renewal_session"] = {"before": None, "after": session}
        await _commit_people_maintenance(
            db, tenant_id=tenant_id, person_id=pid, actor_user_id=current_user.member_id,
            changed=changed, request=request, action="people_licence_renewed",
        )
    except BaseException:
        await db.rollback()
        plr.discard_staged(tenant_slug, saved_keys)  # copies that no committed row references
        raise
    plr.discard_staged(tenant_slug, [t["k"] for t in tokens.values()])  # staged files are consumed
    await db.refresh(person)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])


@router.post("/{person_id}/reactivate", response_model=PeoplePatchResultOut)
async def reactivate_person(
    person_id: int,
    payload: PeopleReactivateRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """SUSPENDED|DISABLED → ACTIVE."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person_id)
        .with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if str(person.status) == PEOPLE_STATUS_ACTIVE:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])
    return await _apply_lifecycle_status(
        db=db,
        person=person,
        tenant_id=tenant_id,
        current_user=current_user,
        request=request,
        new_status=PEOPLE_STATUS_ACTIVE,
        reason=payload.reason,
        action="people_reactivate",
    )


@router.patch("/{person_id}", response_model=PeoplePatchResultOut)
async def patch_person_core(
    person_id: int,
    payload: PeopleCorePatch,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Update canonical `people` core fields; list linked operational `drivers` ids (contact is not copied)."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person_id)
        .with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    data = payload.model_dump(exclude_unset=True)
    if payload.employment_history is not None:
        data["employment_history"] = normalize_employment_history_for_storage(payload.employment_history)
    if payload.personal_references is not None:
        data["personal_references"] = normalize_personal_references_for_storage(payload.personal_references)
    credential_patch = {k: data.pop(k) for k in list(data.keys()) if k in CREDENTIAL_PATCH_KEYS}
    if not data and not credential_patch:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    if "postal_code" in data or "country" in data:
        effective_country = data["country"] if "country" in data else person.country
        effective_postal = data["postal_code"] if "postal_code" in data else person.postal_code
        try:
            normalized_postal = normalize_postal_for_country(effective_country, effective_postal)
        except ValueError as exc:
            is_ca = str(exc) == "postal_code_invalid_ca"
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Postal code must look like A1A 1A1." if is_ca else "ZIP code must be 12345 or 12345-6789.",
            ) from exc
        if "postal_code" in data:
            data["postal_code"] = normalized_postal

    if any(data.get(k) for k in ("mobile_phone", "work_phone", "home_phone")) and await is_owner_person(
        tenant_id=tenant_id, person_user_id=person.user_id
    ):
        for k in ("mobile_phone", "work_phone", "home_phone"):
            if data.get(k):
                data[k] = to_e164(data[k]) or data[k]  # the owner's numbers are stored E.164

    changed: dict[str, Any] = {}
    for key, new_val in data.items():
        old = getattr(person, key)
        try:
            validate_people_core_patch_field_value(key, new_val)
        except ValueError as exc:
            code = str(exc)
            if code.endswith("_cannot_be_empty"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{key.replace('_', ' ')} cannot be empty.",
                ) from exc
            if code.endswith("_cannot_be_null"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{key} must be true or false; it cannot be cleared.",
                ) from exc
            if code == "tax_id_last4_invalid":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Tax ID last 4 must be exactly 4 digits.",
                ) from exc
            if code == "tax_id_type_invalid":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Tax ID type must be SSN or SIN.",
                ) from exc
            raise
        # Normalize email to str for comparison/storage
        if key == "email" and new_val is not None:
            new_val = str(new_val).strip() or None
        if key == "email" and new_val != old:
            try:
                await assert_people_email_unique_within_tenant(
                    db,
                    tenant_id=tenant_id,
                    email=new_val,
                    exclude_person_id=int(person.id),
                )
            except ValueError as exc:
                if str(exc) == "people_email_duplicate":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Another person in this company already uses this email.",
                    ) from exc
                raise
        if old != new_val:
            changed[key] = {"before": old, "after": new_val}
            setattr(person, key, new_val)

    credential_changed: dict[str, Any] = {}
    if credential_patch:
        try:
            credential_changed = await upsert_credentials_from_people_patch(
                db,
                tenant_id=tenant_id,
                person_id=int(person.id),
                patch=credential_patch,
            )
        except LicenceRuleError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        changed.update(credential_changed)

    if not changed:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    synced = (
        [int(person.id)]
        if await person_has_active_driver_role(db, tenant_id=tenant_id, person_id=int(person.id))
        else []
    )

    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        orig = str(exc.orig or exc).lower()
        if "uq_people_tenant_email_norm" in orig:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another person in this company already uses this email.",
            ) from exc
        if "not-null" in orig or "null value" in orig or "violates not-null" in orig:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid value: a required field cannot be empty.",
            ) from exc
        raise

    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=int(person.id),
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action="people_core_patch",
    )
    await db.refresh(person)
    await sync_owner_profile_from_person(tenant_id=tenant_id, person=person, changed_keys=set(changed))
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=synced)
