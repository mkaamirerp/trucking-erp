from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoredFile, download_response, get_durable_storage, readable_path, save_person_doc_upload
from app.deps.admin import has_full_access
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.models.people_document import (
    PeopleDocument,
    REVIEW_STATUS_ACCEPTED,
    REVIEW_STATUS_REJECTED,
    REVIEW_STATUS_REQUESTED,
    REVIEW_STATUS_UPLOADED,
)
from app.services.people_directory.audit import write_people_patch_audit
from app.models.people_document_file import PeopleDocumentFile
from app.models.person import Person
from app.schemas.people_documents import (
    PeopleDocumentCreatePath,
    PeopleDocumentFileOut,
    PeopleDocumentOut,
    PeopleDocumentReviewBody,
    PeopleDocumentTokenUploadOut,
    PeopleDocumentUploadSessionItem,
    PeopleDocumentUploadSessionOut,
)
from app.deps.entitlements import require_tenant_subscription_active
from app.services.people_directory.documents import deactivate_replaced_people_document_files, mark_employee_driver_license_on_file_after_upload, mark_people_document_uploaded_pending_review, promote_people_document_to_current_on_accept, resolve_people_document_upload_token, retire_superseded_people_dl_documents

router = APIRouter(tags=["People Documents"], dependencies=[Depends(require_entitlement("people_documents"))])

_PEOPLE_DL_DOC_TYPES = frozenset({"CDL_FRONT", "CDL_BACK"})


async def _replace_people_dl_file_with_preprocess_if_possible(
    *,
    tenant_slug: str,
    person_id: int,
    document_id: int,
    doc_type: str,
    stored: StoredFile,
    doc_file: PeopleDocumentFile,
) -> None:
    """Run onboarding OpenCV dewarp on People DL uploads; store processed JPEG when successful."""
    if doc_type not in _PEOPLE_DL_DOC_TYPES:
        return
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    with readable_path(stored.storage_key, "people_docs", tenant_slug) as image_path:
        processed = await asyncio.to_thread(run_applicant_dl_opencv, str(image_path), doc_type)
    if not (processed.success and processed.jpeg_bytes):
        return
    durable = get_durable_storage()
    stored_processed = await durable.save_bytes(
        tenant_slug,
        "people_docs",
        "person",
        f"{person_id}/doc/{document_id}",
        processed.jpeg_bytes,
        filename_hint=f"{doc_type.lower()}_processed.jpg",
        content_type="image/jpeg",
    )
    doc_file.storage_key = stored_processed.storage_key
    doc_file.original_filename = stored_processed.original_filename or f"{doc_type}_processed.jpg"
    doc_file.content_type = "image/jpeg"
    doc_file.file_size_bytes = len(processed.jpeg_bytes)
    if stored_processed.sha256:
        doc_file.sha256 = stored_processed.sha256


async def _finalize_people_document_upload(
    db: AsyncSession,
    *,
    tenant_id: int,
    doc: PeopleDocument,
    doc_file: PeopleDocumentFile,
    actor_user_id: int | None,
) -> None:
    doc_type = str(doc.doc_type)
    if doc_type in _PEOPLE_DL_DOC_TYPES:
        await deactivate_replaced_people_document_files(
            db,
            tenant_id=tenant_id,
            document_id=int(doc.id),
            keep_file_id=int(doc_file.id),
        )
        mark_employee_driver_license_on_file_after_upload(doc, reviewed_by_user_id=actor_user_id)
        await promote_people_document_to_current_on_accept(
            db,
            tenant_id=tenant_id,
            person_id=int(doc.person_id),
            doc_type=doc_type,
            document_id=int(doc.id),
        )
        await retire_superseded_people_dl_documents(
            db,
            tenant_id=tenant_id,
            person_id=int(doc.person_id),
            doc_type=doc_type,
            keep_document_id=int(doc.id),
        )
        return
    mark_people_document_uploaded_pending_review(doc)


async def require_full_access_people_documents(
    user: CurrentUser = Depends(get_current_user),
) -> None:
    if not has_full_access(user.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Full access role required to create or modify people documents",
        )


_WRITES = [Depends(require_full_access_people_documents)]


async def _audit_people_document(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    actor_user_id: int | None,
    action: str,
    changed: dict,
) -> None:
    await write_people_patch_audit(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=actor_user_id,
        changed=changed,
        ip=None,
        user_agent=None,
        action=action,
        required=True,
    )


async def _assert_person_in_tenant(db: AsyncSession, tenant_id: int, person_id: int) -> Person:
    person = await db.scalar(
        select(Person).where(Person.id == person_id, Person.tenant_id == tenant_id)
    )
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    return person


async def _list_docs_for_person(
    db: AsyncSession, tenant_id: int, person_id: int, include_inactive: bool
) -> list[PeopleDocument]:
    q = select(PeopleDocument).where(
        PeopleDocument.person_id == person_id,
        PeopleDocument.tenant_id == tenant_id,
    )
    if not include_inactive:
        q = q.where(PeopleDocument.is_active.is_(True))
    res = await db.execute(q.order_by(PeopleDocument.id.desc()))
    return list(res.scalars().all())


@router.get("/people-documents/{person_id}", response_model=list[PeopleDocumentOut])
async def list_people_documents(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    include_inactive: bool = Query(False),
    db: AsyncSession = Depends(get_tenant_db),
):
    await _assert_person_in_tenant(db, tenant_id, person_id)
    from app.services.people_directory.documents import reconcile_people_documents_accepted_from_approved_applications

    updated = await reconcile_people_documents_accepted_from_approved_applications(
        db, tenant_id=tenant_id, person_id=person_id
    )
    if updated:
        await db.commit()
    return await _list_docs_for_person(db, tenant_id, person_id, include_inactive)


@router.post("/people-documents/{person_id}", response_model=PeopleDocumentOut, dependencies=_WRITES)
async def create_people_document_for_person(
    person_id: int,
    payload: PeopleDocumentCreatePath,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    await _assert_person_in_tenant(db, tenant_id, person_id)
    if payload.doc_type in {"CDL", "DRIVER_LICENSE"} and payload.is_current:
        await db.execute(
            update(PeopleDocument)
            .where(
                PeopleDocument.person_id == person_id,
                PeopleDocument.tenant_id == tenant_id,
                PeopleDocument.doc_type == payload.doc_type,
                PeopleDocument.is_current.is_(True),
            )
            .values(is_current=False)
        )

    doc = PeopleDocument(**payload.model_dump(), person_id=person_id, tenant_id=tenant_id)
    db.add(doc)
    await db.flush()
    await _audit_people_document(
        db,
        tenant_id=tenant_id,
        person_id=person_id,
        actor_user_id=current_user.member_id,
        action="people_document_create",
        changed={"people_document_id": {"before": None, "after": doc.id}, "doc_type": {"before": None, "after": payload.doc_type}},
    )
    await db.commit()
    await db.refresh(doc)
    return doc


@router.post("/people-documents/{document_id}/deactivate", response_model=PeopleDocumentOut, dependencies=_WRITES)
async def deactivate_people_document(
    document_id: int,
    tenant_id: int = Depends(require_tenant),
    reason: str | None = None,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    doc = await db.scalar(
        select(PeopleDocument).where(PeopleDocument.id == document_id, PeopleDocument.tenant_id == tenant_id)
    )
    if not doc:
        raise HTTPException(status_code=404, detail="People document not found")
    if not doc.is_active:
        return doc
    doc.is_active = False
    doc.deactivated_at = datetime.now(timezone.utc)
    doc.deactivated_reason = reason
    await _audit_people_document(
        db,
        tenant_id=tenant_id,
        person_id=int(doc.person_id),
        actor_user_id=current_user.member_id,
        action="people_document_deactivate",
        changed={"people_document_id": {"before": document_id, "after": document_id}, "reason": {"before": None, "after": reason}},
    )
    await db.commit()
    await db.refresh(doc)
    return doc


@router.post("/people-documents/{document_id}/review", response_model=PeopleDocumentOut, dependencies=_WRITES)
async def review_people_document(
    document_id: int,
    body: PeopleDocumentReviewBody,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    doc = await db.scalar(
        select(PeopleDocument).where(PeopleDocument.id == document_id, PeopleDocument.tenant_id == tenant_id)
    )
    if not doc:
        raise HTTPException(status_code=404, detail="People document not found")
    has_file = await db.scalar(
        select(PeopleDocumentFile.id)
        .where(
            PeopleDocumentFile.people_document_id == document_id,
            PeopleDocumentFile.tenant_id == tenant_id,
            PeopleDocumentFile.is_active.is_(True),
        )
        .limit(1)
    )
    action = body.action
    prior = doc.review_status
    now = datetime.now(timezone.utc)

    if action == "ACCEPT":
        if not has_file:
            raise HTTPException(status_code=400, detail="No file uploaded for this document")
        doc.review_status = REVIEW_STATUS_ACCEPTED
        doc.reviewed_at = now
        doc.reviewed_by_user_id = current_user.member_id
        await promote_people_document_to_current_on_accept(
            db,
            tenant_id=tenant_id,
            person_id=int(doc.person_id),
            doc_type=str(doc.doc_type),
            document_id=int(doc.id),
        )
        audit_action = "people_document_review_accept"
    elif action == "CLEAR":
        if prior != REVIEW_STATUS_ACCEPTED:
            raise HTTPException(
                status_code=400,
                detail="Clear acceptance only applies to accepted documents",
            )
        doc.review_status = REVIEW_STATUS_UPLOADED
        doc.reviewed_at = None
        doc.reviewed_by_user_id = None
        audit_action = "people_document_review_clear"
    elif action == "REJECT":
        if not has_file:
            raise HTTPException(status_code=400, detail="No file uploaded for this document")
        if prior == REVIEW_STATUS_ACCEPTED and doc.is_current:
            raise HTTPException(
                status_code=400,
                detail="Use clear acceptance to undo acceptance on the current document",
            )
        doc.review_status = REVIEW_STATUS_REJECTED
        doc.reviewed_at = now
        doc.reviewed_by_user_id = current_user.member_id
        audit_action = "people_document_review_reject"
    else:
        raise HTTPException(status_code=400, detail="Invalid review action")

    await _audit_people_document(
        db,
        tenant_id=tenant_id,
        person_id=int(doc.person_id),
        actor_user_id=current_user.member_id,
        action=audit_action,
        changed={
            "people_document_id": {"before": document_id, "after": document_id},
            "review_status": {"before": prior, "after": doc.review_status},
            "review_action": {"before": None, "after": action},
        },
    )
    await db.commit()
    await db.refresh(doc)
    return doc


@router.post("/people-documents/{document_id}/files", response_model=PeopleDocumentFileOut, dependencies=_WRITES)
async def upload_people_document_file(
    document_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    doc = await db.scalar(
        select(PeopleDocument).where(PeopleDocument.id == document_id, PeopleDocument.tenant_id == tenant_id)
    )
    if not doc:
        raise HTTPException(status_code=404, detail="People document not found")
    if not doc.is_active:
        raise HTTPException(status_code=400, detail="People document is inactive")

    stored = await save_person_doc_upload(tenant_slug, int(doc.person_id), document_id, file)

    doc_file = PeopleDocumentFile(
        people_document_id=document_id,
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        content_type=stored.content_type,
        file_size_bytes=stored.file_size_bytes,
        sha256=stored.sha256,
        is_active=True,
        tenant_id=tenant_id,
    )
    await _replace_people_dl_file_with_preprocess_if_possible(
        tenant_slug=tenant_slug,
        person_id=int(doc.person_id),
        document_id=document_id,
        doc_type=str(doc.doc_type),
        stored=stored,
        doc_file=doc_file,
    )
    db.add(doc_file)
    await db.flush()
    await _finalize_people_document_upload(
        db,
        tenant_id=tenant_id,
        doc=doc,
        doc_file=doc_file,
        actor_user_id=current_user.member_id,
    )
    await _audit_people_document(
        db,
        tenant_id=tenant_id,
        person_id=int(doc.person_id),
        actor_user_id=current_user.member_id,
        action="people_document_upload",
        changed={
            "people_document_id": {"before": document_id, "after": document_id},
            "file_id": {"before": None, "after": int(doc_file.id)},
        },
    )
    await db.commit()
    await db.refresh(doc_file)
    return doc_file


@router.get("/people-documents/{document_id}/files", response_model=list[PeopleDocumentFileOut])
async def list_people_document_files(
    document_id: int,
    tenant_id: int = Depends(require_tenant),
    include_inactive: bool = Query(False),
    db: AsyncSession = Depends(get_tenant_db),
):
    doc = await db.scalar(
        select(PeopleDocument).where(PeopleDocument.id == document_id, PeopleDocument.tenant_id == tenant_id)
    )
    if not doc:
        raise HTTPException(status_code=404, detail="People document not found")
    q = select(PeopleDocumentFile).where(
        PeopleDocumentFile.people_document_id == document_id,
        PeopleDocumentFile.tenant_id == tenant_id,
    )
    if not include_inactive:
        q = q.where(PeopleDocumentFile.is_active.is_(True))
    res = await db.execute(q.order_by(PeopleDocumentFile.id.desc()))
    return list(res.scalars().all())


@router.get("/people-documents/{document_id}/files/{file_id}/download")
async def download_people_document_file(
    document_id: int,
    file_id: int,
    include_inactive: bool = Query(False, description="History view: also serve a retired (replaced) file"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    conds = [
        PeopleDocumentFile.id == file_id,
        PeopleDocumentFile.people_document_id == document_id,
        PeopleDocumentFile.tenant_id == tenant_id,
    ]
    if not include_inactive:
        conds.append(PeopleDocumentFile.is_active.is_(True))
    doc_file = await db.scalar(select(PeopleDocumentFile).where(*conds))
    if not doc_file:
        raise HTTPException(status_code=404, detail="File not found")
    import mimetypes

    guessed, _ = mimetypes.guess_type(doc_file.original_filename or "")
    content_type = doc_file.content_type or guessed or "application/octet-stream"
    return download_response(
        doc_file.storage_key,
        module="people_docs",
        tenant_slug=tenant_slug,
        content_type=content_type,
        filename=doc_file.original_filename or "document",
        disposition="inline",
    )


upload_public_router = APIRouter(
    prefix="/api/v1/people-document-upload",
    tags=["people-document-upload"],
)

_APPLICANT_SUBSCRIPTION = [Depends(require_tenant_subscription_active)]


@upload_public_router.get("/session", response_model=PeopleDocumentUploadSessionOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def get_people_document_upload_session(
    token: str = Query(..., description="Upload link token from HR email"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    try:
        access = await resolve_people_document_upload_token(db, tenant_id=tenant_id, raw_token=token)
    except ValueError as exc:
        if str(exc) == "invalid_or_expired_token":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired upload link") from exc
        raise
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == int(access.person_id))
    )
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    doc_ids = [int(x) for x in (access.document_ids or []) if x is not None]
    if not doc_ids:
        return PeopleDocumentUploadSessionOut(
            person_id=int(person.id),
            person_name=f"{person.first_name} {person.last_name}".strip(),
            items=[],
        )
    result = await db.scalars(
        select(PeopleDocument).where(
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.id.in_(doc_ids),
            PeopleDocument.is_active.is_(True),
        )
    )
    items = [
        PeopleDocumentUploadSessionItem(
            document_id=int(d.id),
            doc_type=str(d.doc_type),
            title=d.title,
            review_status=str(d.review_status),
        )
        for d in result.all()
    ]
    return PeopleDocumentUploadSessionOut(
        person_id=int(person.id),
        person_name=f"{person.first_name} {person.last_name}".strip(),
        items=items,
    )


@upload_public_router.post("/upload", response_model=PeopleDocumentTokenUploadOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def upload_people_document_via_token(
    token: str = Query(..., description="Upload link token"),
    document_id: int = Query(..., description="People document id from session"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_tenant_db),
):
    try:
        access = await resolve_people_document_upload_token(db, tenant_id=tenant_id, raw_token=token)
    except ValueError as exc:
        if str(exc) == "invalid_or_expired_token":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired upload link") from exc
        raise
    allowed_ids = {int(x) for x in (access.document_ids or [])}
    if int(document_id) not in allowed_ids:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Document not included in this upload link")

    doc = await db.scalar(
        select(PeopleDocument).where(
            PeopleDocument.tenant_id == tenant_id,
            PeopleDocument.id == document_id,
            PeopleDocument.person_id == int(access.person_id),
            PeopleDocument.is_active.is_(True),
        )
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="People document not found")
    if doc.review_status not in {REVIEW_STATUS_REQUESTED, REVIEW_STATUS_UPLOADED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This document is not open for upload")

    stored = await save_person_doc_upload(tenant_slug, int(doc.person_id), document_id, file)
    doc_file = PeopleDocumentFile(
        people_document_id=document_id,
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        content_type=stored.content_type,
        file_size_bytes=stored.file_size_bytes,
        sha256=stored.sha256,
        is_active=True,
        tenant_id=tenant_id,
    )
    await _replace_people_dl_file_with_preprocess_if_possible(
        tenant_slug=tenant_slug,
        person_id=int(doc.person_id),
        document_id=document_id,
        doc_type=str(doc.doc_type),
        stored=stored,
        doc_file=doc_file,
    )
    db.add(doc_file)
    await db.flush()
    await _finalize_people_document_upload(
        db,
        tenant_id=tenant_id,
        doc=doc,
        doc_file=doc_file,
        actor_user_id=None,
    )
    await _audit_people_document(
        db,
        tenant_id=tenant_id,
        person_id=int(doc.person_id),
        actor_user_id=None,
        action="people_document_applicant_upload",
        changed={
            "people_document_id": {"before": document_id, "after": document_id},
            "file_id": {"before": None, "after": int(doc_file.id)},
            "via_upload_token": {"before": None, "after": True},
        },
    )
    await db.commit()
    await db.refresh(doc)
    await db.refresh(doc_file)
    return PeopleDocumentTokenUploadOut(
        document_id=int(doc.id),
        file_id=int(doc_file.id),
        review_status=str(doc.review_status),
    )
