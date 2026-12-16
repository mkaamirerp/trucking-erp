"""The one tenant email service: every business module sends company email through ``send_tenant_email`` (owner 2026-12-12).

Platform mail (OTP, password reset, security notices) is NOT here: it stays on the platform sender in ``app/utils/email.py``.

A send is resolved only through (tenant, purpose): the company's own module mapping names the mailbox. There is no
default mailbox, no fallback to another purpose, another company or the platform sender: a missing mapping, a disabled
mailbox, an untested or changed mailbox, a missing password all raise ``CompanyMailNotConfigured`` with a code.

Who sent it: ``EmailActor.person`` (an employee: must be current staff with an active grant on the mailbox) or
``EmailActor.system`` (an automated event: module/event named). The audit row records the tenant, purpose, event,
mailbox, the actor (person id or system actor) and the recipient's domain only: never a password, subject or body.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict, dataclass
from types import SimpleNamespace

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.tenant_company_email import PURPOSES, TenantCompanyEmailMapping, TenantCompanyMailbox, TenantCompanyMailboxAccess
from app.services import company_email_settings as mailboxes
from app.services.audit_events import write_audit_event
from app.utils import tenant_smtp
from app.utils.email import CompanyMailNotConfigured

logger = logging.getLogger(__name__)


class MailboxAccessDenied(PermissionError):
    """The person may not send through this mailbox (no grant, or no longer current staff)."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


class TenantEmailSendFailed(RuntimeError):
    """The mail server did not accept the message. The message is plain words, never a password."""


@dataclass(frozen=True)
class EmailActor:
    """Who caused the email. Plain data so a background job or queue can carry it and the audit keeps it."""
    kind: str  # "person" | "system"
    person_id: int | None = None
    user_id: str | None = None  # signed-in login of the person (audit actor)
    system_actor: str | None = None  # automated sender name, for example "offer_service"
    initiated_by_user_id: str | None = None  # a system send triggered by a signed-in user (for example HR pressing Send)
    source: str = "api"  # audit source: api | background_job | system_rule

    @classmethod
    def person(cls, person_id: int, user_id: str | None = None, source: str = "api") -> "EmailActor":
        return cls(kind="person", person_id=int(person_id), user_id=str(user_id) if user_id is not None else None, source=source)

    @classmethod
    def system(cls, name: str, *, initiated_by_user_id: str | None = None, source: str = "system_rule") -> "EmailActor":
        return cls(kind="system", system_actor=name, initiated_by_user_id=str(initiated_by_user_id) if initiated_by_user_id is not None else None, source=source)

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "EmailActor":
        return cls(**data)


@dataclass(frozen=True)
class SentMail:
    mailbox_id: int
    sender_email: str
    purpose: str


async def _audit_send(tdb, *, tenant_id: int, action: str, purpose: str, event: str, actor: EmailActor, recipient: str,
                      mailbox: TenantCompanyMailbox | None, code: str | None = None, correlation_id: str | None = None) -> None:
    context = {
        "tenant_id": tenant_id, "purpose": purpose, "event": event, "actor_kind": actor.kind, "person_id": actor.person_id,
        "system_actor": actor.system_actor, "initiated_by_user_id": actor.initiated_by_user_id,
        "mailbox_id": mailbox.id if mailbox else None, "mailbox_email": mailbox.sender_email if mailbox else None,
        "config_version": mailbox.config_version if mailbox else None, "recipient_domain": recipient.rpartition("@")[2], "code": code,
    }
    user = actor.user_id if actor.user_id is not None else actor.initiated_by_user_id
    await write_audit_event(
        tdb, tenant_id=tenant_id, module="email", entity_type="company_mailbox", entity_id=mailbox.id if mailbox else f"purpose:{purpose}",
        action=action, source=actor.source, actor_type="user" if actor.kind == "person" else ("job" if actor.source == "background_job" else "system"),
        actor_user_id=int(user) if user is not None and str(user).isdigit() else None,
        actor_label=f"person:{actor.person_id}" if actor.kind == "person" else f"system:{actor.system_actor}",
        correlation_id=correlation_id, context_json={k: v for k, v in context.items() if v is not None}, visibility="admin_sensitive", best_effort=True,
    )
    await tdb.commit()


async def _resolve(tdb, tenant_id: int, purpose: str, mailbox_id: int | None, actor: EmailActor):
    """The mailbox for this send, after every check. Returns (mailbox, person or None)."""
    try:
        if mailbox_id is not None:
            mailbox = await mailboxes.get_mailbox(tdb, tenant_id, int(mailbox_id))
        else:
            mapping = await tdb.scalar(select(TenantCompanyEmailMapping).where(
                TenantCompanyEmailMapping.tenant_id == tenant_id, TenantCompanyEmailMapping.purpose == purpose))
            if mapping is None:
                raise CompanyMailNotConfigured(f"No company mailbox is assigned to {PURPOSES[purpose]}. Assign one in Settings, Company email, Module Mapping.", "no_mapping")
            mailbox = await mailboxes.get_mailbox(tdb, tenant_id, int(mapping.mailbox_id))
    except mailboxes.MailboxNotFound:
        raise CompanyMailNotConfigured("The assigned company mailbox no longer exists.", "mailbox_not_found") from None

    person = None
    if actor.kind == "person":
        try:
            person = await mailboxes._person(tdb, tenant_id, int(actor.person_id))
        except mailboxes.MailboxNotFound:
            raise MailboxAccessDenied("This person is not part of the company.", "person_not_found") from None
        if not mailboxes.person_is_current(person):
            raise MailboxAccessDenied("This person is no longer active staff, so cannot send company email.", "person_not_current")
        grant = await tdb.scalar(select(TenantCompanyMailboxAccess.id).where(
            TenantCompanyMailboxAccess.tenant_id == tenant_id, TenantCompanyMailboxAccess.mailbox_id == mailbox.id,
            TenantCompanyMailboxAccess.person_id == person.id, TenantCompanyMailboxAccess.revoked_at.is_(None)).limit(1))
        if grant is None:
            raise MailboxAccessDenied("This person has not been given access to this company mailbox.", "no_mailbox_access")

    if not mailbox.is_active:
        raise CompanyMailNotConfigured(f"The company mailbox {mailbox.sender_email} is disabled. Activate it in Settings, Company email.", "mailbox_inactive")
    if not mailbox.verified:
        raise CompanyMailNotConfigured(f"The company mailbox {mailbox.sender_email} has not passed its test since it was last changed. Test it in Settings, Company email.", "mailbox_unverified")
    if not mailbox.credential_ref:
        raise CompanyMailNotConfigured(f"The company mailbox {mailbox.sender_email} has no password stored.", "no_password")
    return mailbox, person


async def _company_name(tenant_id: int) -> str | None:
    from app.services.company_profile import fetch_company_profile

    profile = await fetch_company_profile(tenant_id)
    if profile is None:
        return None
    return (getattr(profile, "operating_name", None) or getattr(profile, "legal_name", None) or "").strip() or None


async def send_tenant_email(
    *, tenant_id: int, purpose: str, to: str, subject: str, body: str, event: str, actor: EmailActor,
    mailbox_id: int | None = None, correlation_id: str | None = None,
    attachments: list[tuple[str, bytes, str]] | None = None,
) -> SentMail:
    """Send one business email from the company's own mailbox. ``purpose`` is a key of PURPOSES (the module). Raises
    ``CompanyMailNotConfigured`` (nothing set up / disabled / untested), ``MailboxAccessDenied`` (person not allowed) or
    ``TenantEmailSendFailed`` (server refused). Every outcome is audited."""
    tenant_id = int(tenant_id)
    if purpose not in PURPOSES:
        raise ValueError(f"Unknown email purpose {purpose!r}")
    if actor.kind == "person" and actor.person_id is None:
        raise ValueError("A person actor needs a person_id")
    recipient = mailboxes.valid_recipient(to)
    async for tdb in open_tenant_session_by_id(tenant_id):
        mailbox: TenantCompanyMailbox | None = None
        try:
            mailbox, person = await _resolve(tdb, tenant_id, purpose, mailbox_id, actor)
        except (CompanyMailNotConfigured, MailboxAccessDenied) as exc:
            await _audit_send(tdb, tenant_id=tenant_id, action="email_blocked", purpose=purpose, event=event, actor=actor,
                              recipient=recipient, mailbox=mailbox, code=exc.code, correlation_id=correlation_id)
            raise
        async with AsyncSessionLocal() as platform_db:
            password = await mailboxes.load_password(platform_db, mailbox)
        if not password:
            await _audit_send(tdb, tenant_id=tenant_id, action="email_blocked", purpose=purpose, event=event, actor=actor,
                              recipient=recipient, mailbox=mailbox, code="no_password", correlation_id=correlation_id)
            raise CompanyMailNotConfigured(f"The company mailbox {mailbox.sender_email} has no password stored.", "no_password")
        company = await _company_name(tenant_id)
        if person is not None:  # "John Smith | Company Name" on the shared mailbox's address
            display = f"{person.first_name} {person.last_name}".strip()
            display = f"{display} | {company}" if company else display
        else:
            display = (mailbox.sender_name or company or "").strip()
        message = mailboxes.build_message(from_name=display, from_email=mailbox.sender_email, to=recipient, subject=subject, body=body,
                                          reply_to=mailbox.sender_email, attachments=attachments)
        connection = mailboxes.connection_for(mailbox, password)
        try:
            await asyncio.get_running_loop().run_in_executor(None, tenant_smtp.send, connection, message)
        except Exception as exc:
            logger.warning("tenant_email_send_failed tenant_id=%s mailbox_id=%s purpose=%s error=%s", tenant_id, mailbox.id, purpose, type(exc).__name__)
            await _audit_send(tdb, tenant_id=tenant_id, action="email_failed", purpose=purpose, event=event, actor=actor, recipient=recipient,
                              mailbox=mailbox, code=type(exc).__name__, correlation_id=correlation_id)
            raise TenantEmailSendFailed(mailboxes.friendly_smtp_error(exc, mailbox)) from None
        await _audit_send(tdb, tenant_id=tenant_id, action="email_sent", purpose=purpose, event=event, actor=actor, recipient=recipient,
                          mailbox=mailbox, correlation_id=correlation_id)
        return SentMail(mailbox_id=int(mailbox.id), sender_email=mailbox.sender_email, purpose=purpose)
    raise CompanyMailNotConfigured("Company email is not available for this company.", "tenant_unavailable")
