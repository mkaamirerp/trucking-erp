"""People directory service: documents (split from people_workspace.py, row 8)."""

from __future__ import annotations

import copy
import logging
from datetime import date, datetime, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.constants.application_role_fields import is_driving_application
from app.models.person import Person
from app.models.people_hire_packet import PeopleHirePacket
from app.models.person_application import PersonApplication
from app.schemas.people_directory import LinkedPersonApplicationSummary
from app.services.people_directory.approval import OnboardingDocumentPromotionError, _INTAKE_TAX_SECRET_KEYS, _coerce_optional_date, intake_payload_scalar, workflow_intake_dict
from app.services.people_directory.audit import write_people_patch_audit


logger = logging.getLogger(__name__)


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
    written: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Copy intake document slots and licence scans onto ``people_documents`` (first approve only).

    If any required storage object is missing or copy fails, raises ``OnboardingDocumentPromotionError``.
    Every durable file this call creates is appended to ``written`` as (key, module, tenant_slug), so the caller can
    delete them if the approval does not commit.
    """
    written = [] if written is None else written
    from app.core.storage import (
        StorageKeyError,
        applicant_blob_exists,
        copy_storage_blob_to_person_document,
        get_durable_storage,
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

    # Owner-Operator equipment files stay with the application (Fleet documents are created later, when staff register
    # the unit): move them to durable storage with the rest of the evidence, but never into People documents.
    from app.constants.equipment_documents import APPLICANT_EQUIPMENT_DOC_SLOTS

    for doc_type in sorted(APPLICANT_EQUIPMENT_DOC_SLOTS):
        slot = documents.get(doc_type)
        if isinstance(slot, dict):
            storage_promote_slots.append((doc_type, slot, "applicant_docs"))

    for side in sorted(ONBOARDING_INTAKE_LICENSE_FILE_KEYS):
        copy_src = _license_people_copy_source(files, side)
        if copy_src is None:
            if is_driving_application(getattr(app, "application_type", None)):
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
        existed = get_durable_storage().exists(storage_key, source_module, tenant_slug)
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

        if not existed:  # never delete a file that was there before this approval
            written.append((durable_app.storage_key, source_module, tenant_slug))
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

        from app.models.people_document import REVIEW_STATUS_ACCEPTED, REVIEW_STATUS_UPLOADED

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

        written.append((stored.storage_key, "people_docs", tenant_slug))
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


def delete_written_durable_files(written: list[tuple[str, str, str]]) -> None:
    """Remove the files an approval created when it did not commit. A delete failure must not hide the real error."""
    from app.core.storage import get_durable_storage

    for storage_key, module, tenant_slug in written:
        try:
            get_durable_storage().delete(storage_key, module, tenant_slug)
        except Exception:
            logger.exception("approval_file_cleanup_failed module=%s key=%s", module, storage_key)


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
        "employee_id": person.employee_id,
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
