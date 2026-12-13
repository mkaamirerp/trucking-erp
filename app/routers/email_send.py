"""Company email sending API (admin): configure and activate a mailbox, see what needs attention, resend, read history.

Tenant comes from the signed-in company only. Passwords are write-only (never in a response, log or audit record). The request
path never talks to a mail server: it records the request; the worker sends. Mounted in app/main.py (2026-12-13). Until migration
em03 is applied to a database (needs separate owner approval) the endpoints answer 500/503 for that company; nothing else is affected."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.services.email_send import dashboard, mailbox_setup as ms, settings as es
from app.services.email_send.requests import Recipient, SendRequestError, create_request, resend_request

router = APIRouter(prefix="/api/v1/email", tags=["email-send"])


def _admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def _actor_id(user: CurrentUser) -> int:
    """The signed-in company user's id (tenant_users.id, bigint). ``user.user.id`` is the login identity and is not this key."""
    tu = user.tenant_user
    if tu is None:
        raise HTTPException(status_code=403, detail="A company user account is required")
    return int(tu.id)


def get_credential_store(tenant_id: int = Depends(require_tenant)):
    """Tenant-scoped AWS SSM SecureString store. Needs SSM_ENV (same variable the platform secrets use). Never the platform secret path."""
    import os
    from app.core.config import settings
    from app.services.email_send.credential_store import SsmCredentialStore
    env = (os.environ.get("EMAIL_SSM_ENV") or os.environ.get("SSM_ENV") or "").strip().lower()
    if not env:
        raise HTTPException(status_code=503, detail="Credential storage is not configured on this server.")
    return SsmCredentialStore.from_settings(tenant_id, env=env, region=settings.aws_region, kms_key_id=os.environ.get("EMAIL_SSM_KMS_KEY_ID") or None)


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
    send_to: str = Field(max_length=320, description="Address that receives the connection-test message")


class ActivateIn(BaseModel):
    role: str = Field(default="department", pattern="^(master|department)$")
    departments: list[str] = []
    replace: bool = False


class DepartmentsIn(BaseModel):
    departments: list[str]
    replace: bool = False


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
        return {"mailbox_id": await ms.create_mailbox(db, tenant_id, body.address, body.display_name, _actor_id(user))}
    except ms.SetupError as e:
        raise _http(e)


@router.post("/mailboxes/{mailbox_id}/configs", status_code=201)
async def new_candidate(mailbox_id: int, body: CandidateIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                        db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    """Creates a candidate config and runs the real test (login AND a test message). It does not activate anything."""
    send_to = body.send_to
    fields = body.model_dump(exclude={"send_to"})
    try:
        cfg = await ms.create_candidate(db, tenant_id, mailbox_id, _actor_id(user), store=store, **fields)
        ok, err = await ms.test_candidate(db, tenant_id, cfg, store, send_to=send_to)
    except ms.SetupError as e:
        raise _http(e)
    return {"config_id": cfg, "verified": ok, "error_class": err}


@router.post("/configs/{config_id}/activate")
async def activate_config(config_id: int, body: ActivateIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    mailbox_id = await db.scalar(text("SELECT mailbox_id FROM public.mailbox_connection_configs WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": config_id})
    if mailbox_id is None:
        raise HTTPException(status_code=404, detail="Configuration not found")
    if body.role == "department":
        conflicts = await es.department_conflicts(db, tenant_id, mailbox_id, body.departments)
        if conflicts and not body.replace:
            raise HTTPException(status_code=409, detail={"message": "Some departments already send from another mailbox.", "conflicts": conflicts})
    try:
        await ms.activate(db, tenant_id, config_id, make_master=body.role == "master")
        if body.role == "department":
            await es.set_departments(db, tenant_id, mailbox_id, body.departments, _actor_id(user))
    except (ms.SetupError, ValueError) as e:
        raise _http(e) if isinstance(e, ms.SetupError) else HTTPException(status_code=422, detail=str(e))
    return {"active": True}


@router.post("/mailboxes/{mailbox_id}/retest")
async def retest(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    try:
        ok, err = await ms.retest_active(db, tenant_id, mailbox_id, store)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": ok, "error_class": err}


@router.post("/mailboxes/{mailbox_id}/disable")
async def disable(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await ms.set_enabled(db, tenant_id, mailbox_id, False)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": True}


@router.post("/mailboxes/{mailbox_id}/enable")
async def enable(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await ms.set_enabled(db, tenant_id, mailbox_id, True)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": True}


@router.put("/mailboxes/{mailbox_id}/departments")
async def change_departments(mailbox_id: int, body: DepartmentsIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    conflicts = await es.department_conflicts(db, tenant_id, mailbox_id, body.departments)
    if conflicts and not body.replace:
        raise HTTPException(status_code=409, detail={"message": "Some departments already send from another mailbox.", "conflicts": conflicts})
    try:
        await es.set_departments(db, tenant_id, mailbox_id, body.departments, _actor_id(user))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"ok": True}


@router.delete("/mailboxes/{mailbox_id}")
async def remove(mailbox_id: int, confirm: bool = False, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    """Archives the mailbox (history is kept). Without confirm=true and with departments assigned, answers 409 and changes nothing."""
    try:
        deps = await ms.remove_mailbox(db, tenant_id, mailbox_id, confirm=confirm)
    except ms.SetupError as e:
        raise HTTPException(status_code=404 if e.code == "not_found" else 409, detail=str(e))
    if deps and not confirm:
        raise HTTPException(status_code=409, detail={"message": "These departments will return to the main mailbox.", "departments": deps})
    return {"removed": True, "departments_returned_to_main": deps}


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
        return {"request_id": await resend_request(db, tenant_id=tenant_id, request_id=request_id, reason=body.reason, user_id=_actor_id(user), scope=body.scope)}
    except SendRequestError as e:
        raise _http(e)


@router.get("/overview")
async def overview(tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    return await es.overview(db, tenant_id)


@router.put("/routes/{module}")
async def set_route(module: str, body: RouteIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await es.set_route(db, tenant_id, module, body.mailbox_id, _actor_id(user))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"ok": True}


@router.post("/mailboxes/{mailbox_id}/test-email", status_code=201)
async def test_email(mailbox_id: int, body: TestEmailIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    """A real email through the unified service from THIS mailbox (module route is not used, so any active mailbox can be proven)."""
    import uuid
    from sqlalchemy import text
    addr = (await db.execute(text("SELECT email_address FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:i AND lifecycle='active'"), {"t": tenant_id, "i": mailbox_id})).scalar()
    if not addr:
        raise HTTPException(status_code=404, detail="Active mailbox not found")
    await es.ensure_system_template(db, tenant_id, "mailbox_test")
    try:
        rid = await create_request(db, tenant_id=tenant_id, module="general", business_event_key=f"mailbox_test:{mailbox_id}:{uuid.uuid4().hex[:12]}", source_module="email",
                                   source_type="mailbox_test", source_id=str(mailbox_id), template_key="mailbox_test", params={"mailbox": addr},
                                   recipients=[Recipient("to", body.recipient.strip(), "manual")], required=False, actor_user_id=_actor_id(user), mailbox_override=mailbox_id)
    except SendRequestError as e:
        raise _http(e)
    return {"request_id": rid}
