"""Company email sending API (admin): configure and activate a mailbox, see what needs attention, resend, read history.

Tenant comes from the signed-in company only. Passwords are write-only (never in a response, log or audit record). The request
path never talks to a mail server: it records the request; the worker sends. NOT mounted in app/main.py until the migration
em03 is approved for the real databases (owner rule 2026-12-13: no migration on existing databases without separate approval)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.services.email_send import dashboard, mailbox_setup as ms
from app.services.email_send.requests import SendRequestError, resend_request

router = APIRouter(prefix="/api/v1/email", tags=["email-send"])


def _admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def get_credential_store():
    """Replaced by the approved secret manager. Until then sending configuration answers 503 instead of storing a password anywhere unapproved."""
    raise HTTPException(status_code=503, detail="Credential storage is not configured on this server yet.")


class DiscoverIn(BaseModel):
    address: str = Field(max_length=320)


class MailboxIn(BaseModel):
    address: str = Field(max_length=320)
    display_name: str = Field(max_length=255)


class CandidateIn(BaseModel):
    host: str = Field(max_length=255)
    port: int = Field(ge=1, le=65535)
    security: str = Field(pattern="^(starttls|tls)$")
    username: str = Field(max_length=320)
    password: str = Field(max_length=512)
    sender_address: str = Field(max_length=320)


class ResendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=240)
    scope: str = Field(default="all", pattern="^(all|failed_only)$")


def _http(exc: Exception) -> HTTPException:
    code = getattr(exc, "code", "")
    return HTTPException(status_code=404 if code == "not_found" else 409 if code in ("in_flight", "not_latest", "already_sent_use_resend") else 422, detail=str(exc))


@router.post("/discover")
async def discover(body: DiscoverIn, _: CurrentUser = Depends(_admin)):
    try:
        d = ms.discover_provider(body.address)
    except ms.SetupError as e:
        raise _http(e)
    return d.__dict__


@router.post("/mailboxes", status_code=201)
async def create_mailbox(body: MailboxIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return {"mailbox_id": await ms.create_mailbox(db, tenant_id, body.address, body.display_name, int(user.user.id))}
    except ms.SetupError as e:
        raise _http(e)


@router.post("/mailboxes/{mailbox_id}/configs", status_code=201)
async def new_candidate(mailbox_id: int, body: CandidateIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                        db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    cfg = await ms.create_candidate(db, tenant_id, mailbox_id, int(user.user.id), store=store, **body.model_dump())
    ok, err = await ms.test_candidate(db, tenant_id, cfg, store)
    return {"config_id": cfg, "verified": ok, "error_class": err}


@router.post("/configs/{config_id}/activate")
async def activate_config(config_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await ms.activate(db, tenant_id, config_id)
    except ms.SetupError as e:
        raise _http(e)
    return {"active": True}


@router.get("/action-required")
async def action_required(module: str | None = None, limit: int = Query(50, ge=1, le=200), tenant_id: int = Depends(require_tenant),
                          _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    return {"counts": await dashboard.counts(db, tenant_id, module=module), "items": await dashboard.action_required(db, tenant_id, module=module, limit=limit),
            "reported_not_received": await dashboard.reported_not_received(db, tenant_id, module=module)}


@router.get("/requests/{request_id}/history")
async def request_history(request_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    h = await dashboard.history(db, tenant_id, request_id)
    if h is None:
        raise HTTPException(status_code=404, detail="Not found")
    return h


@router.post("/requests/{request_id}/resend", status_code=201)
async def resend(request_id: int, body: ResendIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return {"request_id": await resend_request(db, tenant_id=tenant_id, request_id=request_id, reason=body.reason, user_id=int(user.user.id), scope=body.scope)}
    except SendRequestError as e:
        raise _http(e)
