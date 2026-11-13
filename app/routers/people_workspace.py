"""Tenant admin People workspace: maintained `people` master data (not onboarding workflow)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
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
from app.models.driver_person_extension import DriverPersonExtension
from app.models.platform import (
    PlatformOwnerProfile,
    PlatformTenant,
    PlatformTenantMember,
    PlatformUser,
    TenantMembership,
)
from app.utils.auth_identity import normalize_auth_email
from app.models.tenant_auth import TenantUser
from app.models.person import DriverProfile, Person
from app.schemas.driver_compensation_setup import DriverCompensationSetupOut, DriverCompensationSetupWrite
from app.schemas.driver_person_extension import DriverPersonExtensionOut, DriverPersonExtensionWrite
from app.models.person import (
    PEOPLE_STATUS_ACTIVE,
    PEOPLE_STATUS_DISABLED,
    PEOPLE_STATUS_SUSPENDED,
)
from app.schemas.people_workspace import (
    DriverProfilePatch,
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
from app.services.driver_compensation_setup import (
    COMPENSATION_CONFLICT_DETAILS,
    apply_people_workspace_compensation_correction,
    compensation_setup_audit_diff,
    get_driver_compensation_setup,
)
from app.services.person_credentials import CREDENTIAL_PATCH_KEYS, upsert_credentials_from_people_patch
from app.services.owner_profile_sync import (
    is_owner_person,
    normalize_postal_for_country,
    sync_owner_profile_from_person,
    to_e164,
)
from app.services.people_workspace import (
    assert_people_email_unique_within_tenant,
    build_people_detail_out,
    build_people_list_items_out,
    driver_role_attached_config_audit_snapshot,
    driver_role_attached_configuration_audit_diff,
    list_people_maintenance_audit_entries,
    create_people_document_request_batch,
    load_people_hire_packet_for_person,
    people_active_only_filter,
    resolve_hire_packet_file,
    people_search_filter,
    person_has_active_driver_role,
    set_person_status,
    sync_driver_profile_license_from_person,
    validate_people_core_patch_field_value,
    sync_operational_drivers_core_from_person,
    write_people_patch_audit,
)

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
    """Required ``tenant_audit_logs`` when ``changed`` is non-empty; rollback entire transaction on failure."""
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
    else:
        owner_rows = await platform_db.scalars(
            select(TenantMembership.user_id).where(
                TenantMembership.tenant_id == int(tenant_id),
                TenantMembership.is_break_glass_owner.is_(True),
            )
        )
        break_glass_ids = {str(uid) for uid in owner_rows.all()}
        for p in rows:
            if p.platform_user_id and str(p.platform_user_id) in break_glass_ids:
                owner_person_ids.add(int(p.id))
    return await build_people_list_items_out(
        db,
        tenant_id=tenant_id,
        people=list(rows),
        owner_person_ids=owner_person_ids,
    )


@router.patch("/{person_id}/driver-profile", response_model=PeoplePatchResultOut)
async def patch_person_driver_profile(
    person_id: int,
    payload: DriverProfilePatch,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Update `driver_profiles` license fields (D2: no copy onto operational ``drivers``)."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if not await person_has_active_driver_role(db, tenant_id=tenant_id, person_id=person_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Driver profile edits require an active DRIVER role on this person",
        )

    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    dp = await db.scalar(
        select(DriverProfile)
        .where(DriverProfile.tenant_id == tenant_id, DriverProfile.person_id == person_id)
        .with_for_update()
    )
    if dp is None:
        dp = DriverProfile(
            tenant_id=tenant_id,
            person_id=person_id,
            license_number=None,
            license_region=None,
            license_expiry=None,
            is_active=True,
        )
        db.add(dp)
        await db.flush()

    changed: dict[str, Any] = {}
    touched_keys: set[str] = set()
    for key in ("license_number", "license_region", "license_expiry", "is_active"):
        if key not in data:
            continue
        new_val = data[key]
        old = getattr(dp, key)
        if old != new_val:
            changed[key] = {"before": old, "after": new_val}
            setattr(dp, key, new_val)
            touched_keys.add(key)

    if not changed:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    synced = await sync_operational_drivers_core_from_person(db, tenant_id=tenant_id, person=person)

    await _commit_people_maintenance(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=current_user.member_id,
        changed=changed,
        request=request,
        action="people_driver_profile_patch",
    )
    await db.refresh(person)
    await db.refresh(dp)
    detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
    return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=synced)


@router.get("/{person_id}/compensation-setup", response_model=DriverCompensationSetupOut)
async def get_person_compensation_setup(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Read payee + current open `compensation_profiles` row via active operational driver (same model as onboarding)."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return await get_driver_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)


@router.patch("/{person_id}/compensation-setup", response_model=PeoplePatchResultOut)
async def patch_person_compensation_setup(
    person_id: int,
    body: DriverCompensationSetupWrite,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Correct compensation on `payees` + open `compensation_profiles` for this person's active operational driver."""
    _require_admin(current_user)
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).with_for_update()
    )
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")

    before = await get_driver_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)
    try:
        await apply_people_workspace_compensation_correction(
            db, tenant_id=tenant_id, person_id=person_id, payload=body
        )
    except ValueError as exc:
        code = str(exc)
        if code == "operational_driver_missing":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Compensation edits require an active operational driver row for this person.",
            ) from exc
        if code == "driver_classification_required_for_payee":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "No payee is linked on the operational driver row. "
                    "Save driver classification (driver person extension) first, then retry — "
                    "or link an existing payee on the operational driver record."
                ),
            ) from exc
        if code == "payee_not_found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payee not found") from exc
        if code in COMPENSATION_CONFLICT_DETAILS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=COMPENSATION_CONFLICT_DETAILS[code]
            ) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code) from exc

    after = await get_driver_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)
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
    response_model=DriverPersonExtensionOut | None,
)
async def get_person_driver_role_configuration(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """People-first read for role-attached driver configuration row (`driver_person_extensions`); null if none yet."""
    _require_admin(current_user)
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if not person:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    row = await db.scalar(
        select(DriverPersonExtension).where(
            DriverPersonExtension.tenant_id == tenant_id,
            DriverPersonExtension.person_id == person_id,
        )
    )
    return row


@router.patch("/{person_id}/driver-role-configuration", response_model=PeoplePatchResultOut)
async def patch_person_driver_role_configuration(
    person_id: int,
    body: DriverPersonExtensionWrite,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    People workspace: upsert role-attached driver configuration on `driver_person_extensions`.

    Concrete table today: driver person extension (not onboarding-specific; workflow remains separate).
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
        select(DriverPersonExtension)
        .where(
            DriverPersonExtension.tenant_id == tenant_id,
            DriverPersonExtension.person_id == person_id,
        )
        .with_for_update()
    )
    before_snap = driver_role_attached_config_audit_snapshot(row)
    data = body.model_dump()
    if row is None:
        row = DriverPersonExtension(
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
    if member_ids and current_user.tenant_user is not None:
        # tenant mode: actors are tenant_users ids; emails come from the company database
        res = await db.execute(
            select(TenantUser.id, TenantUser.email_norm).where(
                TenantUser.tenant_id == tenant_id, TenantUser.id.in_(member_ids)
            )
        )
        emails = {int(i): str(em) for i, em in res.all()}
    elif member_ids:
        res = await platform_db.execute(
            select(PlatformTenantMember.id, PlatformUser.email)
            .join(PlatformUser, PlatformUser.id == PlatformTenantMember.platform_user_id)
            .where(PlatformTenantMember.id.in_(member_ids))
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
    from app.services.people_workspace import ONBOARDING_INTAKE_DOCUMENT_TYPES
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
    """Status change + mandatory tenant_audit_logs write in one transaction."""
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
        credential_changed = await upsert_credentials_from_people_patch(
            db,
            tenant_id=tenant_id,
            person_id=int(person.id),
            patch=credential_patch,
        )
        changed.update(credential_changed)

    if not changed:
        detail = await build_people_detail_out(db, tenant_id=tenant_id, person=person)
        return PeoplePatchResultOut(person=detail, linked_operational_driver_ids=[])

    synced = await sync_operational_drivers_core_from_person(db, tenant_id=tenant_id, person=person)
    await sync_driver_profile_license_from_person(
        db,
        tenant_id=tenant_id,
        person=person,
        changed_keys=set(credential_changed.keys()),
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
