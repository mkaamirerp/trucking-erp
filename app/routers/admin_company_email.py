"""Company email management (tenant admin): mailboxes, module mapping, who may use which mailbox. Owner 2026-12-12.

The tenant comes from the signed-in company (``require_tenant``), never from the request body or URL. A mailbox or
person id that belongs to another company answers 404, the same as an id that does not exist. The SMTP password is
write-only: it is never in any response, log or audit record. Managing mailboxes (this file) is separate from sending
through one (``app/services/tenant_email.py``, which checks the person's access).
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.person import Person
from app.models.tenant_company_email import PURPOSES, TenantCompanyMailbox
from app.services import company_email_settings as svc

router = APIRouter(prefix="/api/v1/admin/company-email", tags=["admin-company-email"])


class MailboxIn(BaseModel):
    sender_name: str | None = Field(default=None, max_length=255)
    sender_email: str = Field(max_length=255)
    description: str | None = Field(default=None, max_length=255)
    smtp_host: str = Field(max_length=255)
    smtp_port: int
    smtp_username: str = Field(max_length=255)
    encryption: str = "starttls"
    smtp_password: str | None = Field(default=None, max_length=512, description="Only when setting or changing it; never returned")
    expected_version: int | None = Field(default=None, description="config_version the admin was looking at (edits only)")


class MailboxTestIn(BaseModel):
    recipient: str = Field(max_length=255)
    expected_version: int | None = None


class MappingsIn(BaseModel):
    assignments: dict[str, int | None]


class MailboxOut(BaseModel):
    id: int
    sender_name: str | None
    sender_email: str
    description: str | None
    provider: str | None
    smtp_host: str
    smtp_port: int
    smtp_username: str
    encryption: str
    has_password: bool
    config_version: int
    status: str  # NOT_TESTED | READY | FAILED
    verified: bool  # the last passed test was on the settings saved now
    is_active: bool
    usable: bool  # active and verified: can send
    last_tested_at: datetime | None
    last_success_at: datetime | None
    last_test_recipient: str | None
    last_test_error: str | None


class PurposeOut(BaseModel):
    code: str
    label: str


class OverviewOut(BaseModel):
    mailboxes: list[MailboxOut]
    purposes: list[PurposeOut]
    mappings: dict[str, int]


class AccessPersonOut(BaseModel):
    person_id: int
    name: str
    granted_at: datetime


class PersonOptionOut(BaseModel):
    person_id: int
    name: str


def _out(m: TenantCompanyMailbox) -> MailboxOut:
    return MailboxOut(
        id=m.id, sender_name=m.sender_name, sender_email=m.sender_email, description=m.description, provider=m.provider,
        smtp_host=m.smtp_host, smtp_port=m.smtp_port, smtp_username=m.smtp_username, encryption=m.encryption,
        has_password=bool(m.credential_ref), config_version=m.config_version, status=m.status, verified=m.verified,
        is_active=m.is_active, usable=m.usable, last_tested_at=m.last_tested_at, last_success_at=m.last_success_at,
        last_test_recipient=m.last_test_recipient, last_test_error=m.last_test_error,
    )


def _admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def _uid(user: CurrentUser) -> str:
    return str(user.user.id)


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, svc.MailboxNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, svc.MailboxVersionConflict):
        return HTTPException(status_code=409, detail=str(exc))
    return HTTPException(status_code=422, detail=str(exc))


_ERRORS = (svc.MailboxInvalid, svc.MailboxNotFound, svc.MailboxVersionConflict)


@router.get("/overview", response_model=OverviewOut)
async def overview(tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), tenant_db: AsyncSession = Depends(get_tenant_db)):
    return OverviewOut(
        mailboxes=[_out(m) for m in await svc.list_mailboxes(tenant_db, tenant_id)],
        purposes=[PurposeOut(code=c, label=l) for c, l in PURPOSES.items()],
        mappings=await svc.get_mappings(tenant_db, tenant_id),
    )


@router.post("/mailboxes", response_model=MailboxOut, status_code=201)
async def create_mailbox(payload: MailboxIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                         tenant_db: AsyncSession = Depends(get_tenant_db), platform_db: AsyncSession = Depends(get_db)):
    try:
        return _out(await svc.save_mailbox(tenant_db, platform_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=None,
                                           **payload.model_dump(exclude={"expected_version"})))
    except _ERRORS as exc:
        raise _http(exc)


@router.put("/mailboxes/{mailbox_id}", response_model=MailboxOut)
async def update_mailbox(mailbox_id: int, payload: MailboxIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                         tenant_db: AsyncSession = Depends(get_tenant_db), platform_db: AsyncSession = Depends(get_db)):
    try:
        return _out(await svc.save_mailbox(tenant_db, platform_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id,
                                           **payload.model_dump()))
    except _ERRORS as exc:
        raise _http(exc)


@router.post("/mailboxes/{mailbox_id}/test", response_model=MailboxOut)
async def test_mailbox(mailbox_id: int, payload: MailboxTestIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                       tenant_db: AsyncSession = Depends(get_tenant_db), platform_db: AsyncSession = Depends(get_db)):
    """Send a real test message from this mailbox. It becomes verified only if the server accepts it and the settings did not change meanwhile."""
    try:
        return _out(await svc.run_test(tenant_db, platform_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id,
                                       recipient=payload.recipient, expected_version=payload.expected_version))
    except _ERRORS as exc:
        raise _http(exc)


@router.post("/mailboxes/{mailbox_id}/activate", response_model=MailboxOut)
async def activate_mailbox(mailbox_id: int, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                           tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        return _out(await svc.set_active(tenant_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id, active=True))
    except _ERRORS as exc:
        raise _http(exc)


@router.post("/mailboxes/{mailbox_id}/disable", response_model=MailboxOut)
async def disable_mailbox(mailbox_id: int, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                          tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        return _out(await svc.set_active(tenant_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id, active=False))
    except _ERRORS as exc:
        raise _http(exc)


@router.put("/mappings", response_model=dict[str, int])
async def put_mappings(payload: MappingsIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                       tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        return await svc.set_mappings(tenant_db, tenant_id=tenant_id, user_id=_uid(user), assignments=payload.assignments)
    except _ERRORS as exc:
        raise _http(exc)


@router.get("/mailboxes/{mailbox_id}/access", response_model=list[AccessPersonOut])
async def mailbox_access(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin),
                         tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        rows = await svc.list_access(tenant_db, tenant_id, mailbox_id)
    except _ERRORS as exc:
        raise _http(exc)
    return [AccessPersonOut(person_id=int(p.id), name=f"{p.first_name} {p.last_name}".strip(), granted_at=a.granted_at) for a, p in rows]


@router.put("/mailboxes/{mailbox_id}/access/{person_id}", status_code=204)
async def grant(mailbox_id: int, person_id: int, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        await svc.grant_access(tenant_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id, person_id=person_id)
    except _ERRORS as exc:
        raise _http(exc)


@router.delete("/mailboxes/{mailbox_id}/access/{person_id}", status_code=204)
async def revoke(mailbox_id: int, person_id: int, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                 tenant_db: AsyncSession = Depends(get_tenant_db)):
    try:
        await svc.revoke_access(tenant_db, tenant_id=tenant_id, user_id=_uid(user), mailbox_id=mailbox_id, person_id=person_id)
    except _ERRORS as exc:
        raise _http(exc)


@router.get("/people/{person_id}/access", response_model=list[MailboxOut])
async def person_access(person_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin),
                        tenant_db: AsyncSession = Depends(get_tenant_db)):
    """The company mailboxes one person may send through (People profile)."""
    try:
        return [_out(m) for m in await svc.list_person_access(tenant_db, tenant_id, person_id)]
    except _ERRORS as exc:
        raise _http(exc)


@router.get("/people", response_model=list[PersonOptionOut])
async def people_options(q: str = Query(default="", max_length=80), tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin),
                         tenant_db: AsyncSession = Depends(get_tenant_db)):
    """Current staff to pick from when granting mailbox access (name search, at most 50)."""
    query = select(Person).where(Person.tenant_id == int(tenant_id), Person.status == "ACTIVE").order_by(Person.last_name, Person.first_name).limit(50)
    for term in q.split():
        like = f"%{term}%"
        query = query.where(or_(Person.first_name.ilike(like), Person.last_name.ilike(like)))
    return [PersonOptionOut(person_id=int(p.id), name=f"{p.first_name} {p.last_name}".strip()) for p in await tenant_db.scalars(query) if svc.person_is_current(p)]
