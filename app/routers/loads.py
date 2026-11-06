from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.enforce import require_pilot_capability
from app.core.storage import download_response
from app.deps.auth import CurrentUser, get_current_user
from app.deps.load_audit_actor import load_audit_actor
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.schemas.load import (
    LoadCancelBody,
    LoadCreate,
    LoadMutationConcurrencyBody,
    LoadNoteCreate,
    LoadNoteOut,
    LoadResponse,
    LoadUpdate,
)
from app.schemas.load_document_parse import (
    LoadDocumentParseResponse,
    LoadReparseProposal,
    LoadRevisedRateConfirmationAttachmentResponse,
)
from app.schemas.custody import (
    CorrectCustodyEventBody,
    CustodyCorrectionResponse,
    LoadCustodyEventListResponse,
    LoadCustodySnapshotResponse,
)
from app.services import future_movement_plans as fmp_service
from app.services import loads as loads_service
from app.services import trips as trips_service
from app.services import load_custody as custody_service
from app.services import load_custody_transitions as custody_transitions
from app.schemas.load_pod_evidence import LoadPodEvidenceListResponse, LoadPodEvidenceOut
from app.services.load_document_parse_orchestrator import (
    LoadReparseError,
    parse_load_workspace_document_orchestrated,
    propose_load_reparse,
)
from app.services.load_parser_pdf_safety import UnsafeLoadPdfError
from app.services.load_parser_duplicate_precheck import DuplicatePrecheckUnavailable
from app.services.load_document_parse_semantic_llm import LoadDocumentParseProviderError
from app.services.load_pod_evidence import (
    PodEvidenceError,
    assert_pod_storage_key_tenant,
    get_load_pod_evidence_row,
    list_load_pod_evidence,
    upload_load_pod_evidence,
    LOAD_POD_MODULE,
)

router = APIRouter(prefix="/loads", tags=["loads"])


def _load_audit_actor(user: CurrentUser) -> tuple[int | None, str | None]:
    return load_audit_actor(user)


def _pod_actor(user: CurrentUser) -> tuple[int | None, str | None]:
    return load_audit_actor(user)


async def _enriched_load_response(db: AsyncSession, tenant_id: int, load) -> LoadResponse:
    """Load read model with trip mirrors and People-canonical nested driver when linked."""
    resp = LoadResponse.model_validate(load)
    return (await loads_service.enrich_load_responses(db, tenant_id, [resp]))[0]


@router.post("", response_model=LoadResponse, status_code=status.HTTP_201_CREATED)
async def create_load(
    payload: LoadCreate,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(require_pilot_capability("loads.records", "create")),
    db: AsyncSession = Depends(get_tenant_db),
):
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.create_load(
        db,
        tenant_id,
        payload,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
    )
    return await _enriched_load_response(db, tenant_id, load)


@router.get("", response_model=dict)
async def list_loads(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(require_pilot_capability("loads.records", "view")),
    db: AsyncSession = Depends(get_tenant_db),
    status: Optional[List[str]] = Query(None),
    driver_id: int | None = Query(None),
    broker_id: int | None = Query(None),
    truck_id: int | None = Query(None),
    trailer_id: int | None = Query(None),
    search: str | None = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=200),
    dispatch_unassigned: bool = Query(False),
):
    if dispatch_unassigned:
        paged = await loads_service.list_dispatch_unassigned_loads(
            db,
            tenant_id=tenant_id,
            page=page,
            size=size,
        )
    else:
        paged = await loads_service.list_loads(
            db,
            tenant_id=tenant_id,
            statuses=status,
            driver_id=driver_id,
            broker_id=broker_id,
            truck_id=truck_id,
            trailer_id=trailer_id,
            search=search,
            page=page,
            size=size,
        )
    items = [LoadResponse.model_validate(item) for item in paged["items"]]
    items = await loads_service.enrich_load_responses(db, tenant_id, items)
    items = await loads_service.attach_cancel_audit(db, tenant_id, items)
    return {**paged, "items": items}


_MAX_PARSE_PDF_BYTES = 20 * 1024 * 1024


@router.post("/parse-document", response_model=LoadDocumentParseResponse)
async def parse_load_workspace_document(
    file: UploadFile = File(...),
    email_thread_id: int | None = Form(None),
    load_id: int | None = Form(None),
    continue_anyway: bool = Form(False),
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Extract normalized load fields from an uploaded PDF for workspace hydration only.
    Does not create or update a load row. Optional thread/load ids are echo-only context.

    Uses the Rate Confirmation v2 product parser (acquisition + clean OpenAI handoff +
    mechanical validation); no PRODUCT_PARSE_DIAGNOSTICS fallback.
    """
    data = await file.read(_MAX_PARSE_PDF_BYTES + 1)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
    if len(data) > _MAX_PARSE_PDF_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="PDF too large")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expected a PDF file")
    try:
        return await parse_load_workspace_document_orchestrated(
            data,
            filename=file.filename or "upload.pdf",
            email_thread_id=email_thread_id,
            load_id=load_id,
            openai_chat_json_schema=None,
            tenant_id=tenant_id,
            db=db,
            continue_anyway=continue_anyway,
        )
    except UnsafeLoadPdfError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DuplicatePrecheckUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Duplicate check unavailable; AI parsing was not started.",
        ) from exc
    except LoadDocumentParseProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.user_message,
        ) from exc


def _read_reparse_pdf(data: bytes) -> None:
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
    if len(data) > _MAX_PARSE_PDF_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="PDF too large")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expected a PDF file")


@router.post(
    "/{load_id}/rate-confirmation-revised-attachment",
    response_model=LoadRevisedRateConfirmationAttachmentResponse,
)
async def attach_revised_rate_confirmation(
    load_id: int,
    request: Request,
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    user=Depends(require_pilot_capability("loads.records", "update")),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Attach a revised rate confirmation PDF. Does not change load business fields."""
    data = await file.read(_MAX_PARSE_PDF_BYTES + 1)
    _read_reparse_pdf(data)
    actor_user_id, actor_label = _load_audit_actor(user)
    result = await loads_service.attach_revised_rate_confirmation_pdf(
        db,
        tenant_id,
        load_id,
        pdf_bytes=data,
        filename=file.filename or "revised-rate-confirmation.pdf",
        tenant_slug=tenant_slug,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
    )
    return LoadRevisedRateConfirmationAttachmentResponse.model_validate(result)


@router.post("/{load_id}/rate-confirmation-reparse", response_model=LoadReparseProposal)
async def reparse_load_rate_confirmation(
    load_id: int,
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    _user=Depends(require_pilot_capability("loads.records", "update")),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Suggest field changes for a revised PDF. Does not change the load or the form."""
    data = await file.read(_MAX_PARSE_PDF_BYTES + 1)
    _read_reparse_pdf(data)
    try:
        return await propose_load_reparse(
            db,
            tenant_id=tenant_id,
            load_id=load_id,
            pdf_bytes=data,
            filename=file.filename or "upload.pdf",
        )
    except LoadReparseError as exc:
        if exc.candidates is not None:
            raise HTTPException(
                status_code=exc.status_code,
                detail={
                    "code": "REPARSE_MATCHES_OTHER_LOAD",
                    "message": exc.detail,
                    "candidates": exc.candidates,
                },
            ) from exc
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except UnsafeLoadPdfError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DuplicatePrecheckUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Duplicate check unavailable; AI parsing was not started.",
        ) from exc


@router.post("/{load_id}/rate-confirmation-reparse/save", response_model=LoadResponse)
async def save_load_reparse(
    load_id: int,
    request: Request,
    file: UploadFile = File(...),
    payload: str = Form(...),
    revised_parse: str = Form(...),
    integrity: str = Form(...),
    expires_at: int = Form(...),
    acknowledgement_required: bool = Form(False),
    acknowledgement_reason: str = Form(""),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    user=Depends(require_pilot_capability("loads.records", "update")),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Save the form, replace the one verified JSON, and keep the original and revised PDFs."""
    import json

    data = await file.read(_MAX_PARSE_PDF_BYTES + 1)
    _read_reparse_pdf(data)
    try:
        update_body = LoadUpdate.model_validate(json.loads(payload))
        revised = json.loads(revised_parse)
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Re-parse save body is not valid") from exc
    if not isinstance(revised, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Re-parse save body is not valid")
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.update_load(
        db,
        tenant_id,
        load_id,
        update_body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
        verified_parse=revised,
        revised_pdf_bytes=data,
        revised_pdf_filename=file.filename or "revised-rate-confirmation.pdf",
        tenant_slug=tenant_slug,
        reparse_integrity=integrity,
        reparse_expires_at=expires_at,
        reparse_acknowledgement_required=acknowledgement_required,
        acknowledgement_reason=acknowledgement_reason,
    )
    return await _enriched_load_response(db, tenant_id, load)


@router.get("/{load_id}", response_model=LoadResponse)
async def get_load_detail(
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(require_pilot_capability("loads.records", "view")),
    db: AsyncSession = Depends(get_tenant_db),
):
    load = await loads_service.get_load(db, tenant_id, load_id)
    if not load:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Load not found")
    resp = LoadResponse.model_validate(load)
    enriched = await loads_service.enrich_load_responses(db, tenant_id, [resp])
    resp = enriched[0]
    verification_text = await loads_service.get_load_verification_extracted_text(db, tenant_id, load_id)
    if verification_text:
        resp = resp.model_copy(update={"verification_extracted_text": verification_text})
    enriched_cancel = await loads_service.attach_cancel_audit(db, tenant_id, [resp])
    resp = enriched_cancel[0]
    override_keys = await loads_service.get_load_parse_manual_override_keys(db, tenant_id, load)
    if override_keys:
        resp = resp.model_copy(update={"parse_manual_override_keys": override_keys})
    return resp


@router.patch("/{load_id}", response_model=LoadResponse)
async def update_load(
    load_id: int,
    payload: LoadUpdate,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(require_pilot_capability("loads.records", "update")),
    db: AsyncSession = Depends(get_tenant_db),
):
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.update_load(
        db,
        tenant_id,
        load_id,
        payload,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
    )
    return await _enriched_load_response(db, tenant_id, load)


@router.post("/{load_id}/confirm-document-snapshot", response_model=LoadResponse)
async def confirm_document_snapshot(
    load_id: int,
    body: LoadMutationConcurrencyBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.confirm_load_customs_document_snapshot(
        db,
        tenant_id,
        load_id,
        confirming_user_id=getattr(user, "user_id", None),
        expected_concurrency_version=body.expected_concurrency_version,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
    )
    return await _enriched_load_response(db, tenant_id, load)


@router.post("/{load_id}/mark-ready", response_model=LoadResponse)
async def mark_load_ready(
    load_id: int,
    body: LoadMutationConcurrencyBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.mark_load_ready(
        db,
        tenant_id,
        load_id,
        expected_concurrency_version=body.expected_concurrency_version,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
    )
    resp = await _enriched_load_response(db, tenant_id, load)
    planned = await trips_service.get_open_planned_trip_for_load(db, tenant_id, load_id)
    updates: dict = {}
    if planned is not None:
        updates["open_planned_trip_id"] = planned[0]
        updates["open_planned_trip_number"] = planned[1]
    fmp_id = await fmp_service.get_open_future_movement_plan_id(db, tenant_id, load_id)
    if fmp_id is not None:
        updates["open_future_movement_plan_id"] = fmp_id
    if updates:
        resp = resp.model_copy(update=updates)
    return resp


@router.post("/{load_id}/cancel", response_model=LoadResponse)
async def cancel_load(
    load_id: int,
    body: LoadCancelBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Commercial cancel — preserves load row and history; closes OPEN TripLoads (Issue I5)."""
    actor_user_id, actor_label = _load_audit_actor(user)
    load = await loads_service.cancel_load(
        db,
        tenant_id,
        load_id,
        expected_concurrency_version=body.expected_concurrency_version,
        reason=body.reason,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=getattr(request.state, "request_id", None),
        source="ui",
    )
    return await _enriched_load_response(db, tenant_id, load)


@router.get("/{load_id}/custody", response_model=LoadCustodySnapshotResponse)
async def get_load_custody(
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> LoadCustodySnapshotResponse:
    """Current custody snapshot for a Load (read-only)."""
    return await custody_service.get_load_custody_snapshot(db, tenant_id, load_id)


@router.get("/{load_id}/custody-events", response_model=LoadCustodyEventListResponse)
async def list_load_custody_events(
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> LoadCustodyEventListResponse:
    """Append-only custody event history for a Load (read-only)."""
    return await custody_service.list_load_custody_events(
        db, tenant_id, load_id, limit=limit, offset=offset
    )


@router.post(
    "/{load_id}/custody-events/{event_id}/correct",
    response_model=CustodyCorrectionResponse,
)
async def correct_load_custody_event(
    load_id: int,
    event_id: int,
    body: CorrectCustodyEventBody,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    _authz=Depends(require_pilot_capability("trips.custody", "transition")),
    db: AsyncSession = Depends(get_tenant_db),
) -> CustodyCorrectionResponse:
    """Append a linked custody correction (F-03 V1). Does not mutate Trip or TripLoad."""
    out = await custody_transitions.correct_load_custody_event(
        db,
        tenant_id,
        load_id,
        event_id,
        body,
        actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
    )
    await db.commit()
    return out


@router.post("/{load_id}/pod", response_model=LoadPodEvidenceOut, status_code=status.HTTP_201_CREATED)
async def upload_load_pod(
    load_id: int,
    request: Request,
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> LoadPodEvidenceOut:
    actor_user_id, actor_label = _pod_actor(user)
    try:
        row = await upload_load_pod_evidence(
            db,
            tenant_id,
            tenant_slug,
            load_id,
            file,
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=getattr(request.state, "request_id", None),
            source="ui",
        )
    except PodEvidenceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"detail": exc.message, "code": exc.code},
        ) from exc
    return LoadPodEvidenceOut.model_validate(row)


@router.get("/{load_id}/pod", response_model=LoadPodEvidenceListResponse)
async def list_load_pod(
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> LoadPodEvidenceListResponse:
    rows = await list_load_pod_evidence(db, tenant_id, load_id)
    return LoadPodEvidenceListResponse(items=[LoadPodEvidenceOut.model_validate(r) for r in rows])


@router.get("/{load_id}/pod/{pod_id}/file")
async def download_load_pod_file(
    load_id: int,
    pod_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> Response:
    row = await get_load_pod_evidence_row(db, tenant_id, load_id, pod_id)
    assert_pod_storage_key_tenant(row, tenant_slug)
    return download_response(
        row.storage_key,
        module=LOAD_POD_MODULE,
        tenant_slug=tenant_slug,
        content_type=row.content_type or "application/octet-stream",
        filename=row.original_filename or f"pod-{pod_id}",
    )


@router.get("/{load_id}/rate-confirmation-pdf")
async def download_load_rate_confirmation_pdf(
    load_id: int,
    revision: int | None = Query(None),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> Response:
    if revision is not None:
        fname, body = await loads_service.read_revised_rate_confirmation_pdf_bytes(
            db, tenant_id, load_id, tenant_slug=tenant_slug, revision=revision
        )
        headers = {"Content-Disposition": f'inline; filename="{fname}"'}
    else:
        from app.services.load_workspace_draft_document import revised_pdf_records

        row, body = await loads_service.read_load_rate_confirmation_pdf_bytes(
            db, tenant_id, load_id, tenant_slug=tenant_slug
        )
        fname = row.filename or "rate-confirmation.pdf"
        headers = {
            "Content-Disposition": f'inline; filename="{fname}"',
            "X-Revised-Rate-Confirmations": str(len(revised_pdf_records(row.accepted_parse_json))),
        }
    return Response(
        content=body,
        media_type="application/pdf",
        headers=headers,
    )


@router.get("/{load_id}/notes", response_model=list)
async def list_load_notes(
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    notes = await loads_service.list_load_notes(db, tenant_id, load_id)
    return [LoadNoteOut.model_validate(n) for n in notes]


@router.post("/{load_id}/notes", response_model=LoadNoteOut, status_code=status.HTTP_201_CREATED)
async def add_load_note(
    load_id: int,
    payload: LoadNoteCreate,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    actor_user_id, actor_label = _load_audit_actor(user)
    note = await loads_service.add_load_note(
        db,
        tenant_id,
        load_id,
        payload.body,
        author_user_id=getattr(user, "user_id", None),
        request_id=getattr(request.state, "request_id", None),
        source="ui",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
    )
    return LoadNoteOut.model_validate(note)


@router.delete("/{load_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_load(
    load_id: int,
    expected_concurrency_version: int = Query(..., ge=1),
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    await loads_service.delete_load(
        db, tenant_id, load_id, expected_concurrency_version=expected_concurrency_version
    )
    return {}
