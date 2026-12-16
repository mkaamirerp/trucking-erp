"""Company email management: a company's own mailboxes, module mapping and who may use which mailbox (owner 2026-12-12).

One central place for everything a company admin configures. Sending is in ``tenant_email.py``.

Rules kept here:
* Every lookup is by the requesting company's tenant id (taken from the request host/login, never from the client).
  A mailbox id from another company is "not found", exactly like an id that does not exist.
* The SMTP password lives only in the platform secret store, one secret (``credential_ref``) per mailbox; it is never
  returned, logged or written to the audit trail.
* ``config_version`` goes up on every delivery-relevant change. A test result is applied only if the version it tested
  is still the saved one (compare-and-set), so READY always means "these exact settings were tested".
* Disabling or changing one mailbox never touches another.
"""
from __future__ import annotations

import asyncio
import json
import logging
import smtplib
import ssl
from datetime import date, datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import Person
from app.models.platform_integration import TenantIntegrationSecret
from app.models.tenant_company_email import (
    ENCRYPTIONS, PURPOSES, STATUS_FAILED, STATUS_NOT_TESTED, STATUS_READY,
    TenantCompanyEmailMapping, TenantCompanyMailbox, TenantCompanyMailboxAccess,
)
from app.services.audit_events import write_audit_event
from app.utils import tenant_smtp
from app.utils.encryption import decrypt_secret, encrypt_secret, generate_credential_ref

logger = logging.getLogger(__name__)

INTEGRATION_TYPE = "company_email"
_DELIVERY_FIELDS = ("sender_email", "smtp_host", "smtp_port", "smtp_username", "encryption")


class MailboxInvalid(ValueError):
    """The settings entered are not usable (message is safe to show the admin)."""


class MailboxNotFound(LookupError):
    """No such mailbox / person in this company (also what another company's id looks like)."""


class MailboxVersionConflict(RuntimeError):
    """The mailbox was changed by someone else since it was loaded or while it was being tested."""


# ---------------------------------------------------------------- secrets (platform secret store)

async def _secret_row(platform_db: AsyncSession, tenant_id: int, credential_ref: str | None) -> TenantIntegrationSecret | None:
    if not credential_ref:
        return None
    return await platform_db.scalar(
        select(TenantIntegrationSecret).where(
            TenantIntegrationSecret.credential_ref == credential_ref,
            TenantIntegrationSecret.tenant_id == int(tenant_id),
            TenantIntegrationSecret.integration_type == INTEGRATION_TYPE,
        ).limit(1)
    )


async def load_password(platform_db: AsyncSession, row: TenantCompanyMailbox) -> str | None:
    secret = await _secret_row(platform_db, int(row.tenant_id), row.credential_ref)
    if not secret:
        return None
    try:
        return json.loads(decrypt_secret(secret.encrypted_payload).decode("utf-8")).get("smtp_password") or None
    except Exception:
        logger.error("company_email_secret_unreadable tenant_id=%s mailbox_id=%s", row.tenant_id, row.id)
        return None


# ---------------------------------------------------------------- validation

def guess_provider(host: str) -> str:
    h = (host or "").lower()
    for needle, name in (("ionos", "IONOS"), ("1and1", "IONOS"), ("gmail", "Google"), ("google", "Google"), ("office365", "Microsoft 365"),
                         ("outlook", "Microsoft 365"), ("zoho", "Zoho"), ("secureserver", "GoDaddy"), ("privateemail", "Namecheap"),
                         ("amazonaws", "Amazon SES"), ("sendgrid", "SendGrid"), ("mailgun", "Mailgun"), ("yahoo", "Yahoo")):
        if needle in h:
            return name
    return "SMTP"


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _validate(*, sender_name: str | None, sender_email: str, smtp_host: str, smtp_port: int, smtp_username: str, encryption: str,
              description: str | None) -> None:
    for label, text in (("Sender name", sender_name), ("Description", description), ("SMTP username", smtp_username)):
        if any(ch in (text or "") for ch in "\r\n\x00"):
            raise MailboxInvalid(f"{label} cannot contain line breaks.")
    local, _, domain = sender_email.rpartition("@")
    if not local or "." not in domain or any(ch.isspace() or ch in "<>,;()\"" for ch in sender_email):
        raise MailboxInvalid("Sender email address is not valid.")
    if not smtp_username:
        raise MailboxInvalid("SMTP username is required.")
    if encryption not in ENCRYPTIONS:
        raise MailboxInvalid("Encryption must be STARTTLS or SSL/TLS.")
    try:
        tenant_smtp.resolve_public_addresses(smtp_host, int(smtp_port))
    except tenant_smtp.SmtpEndpointRefused as exc:
        raise MailboxInvalid(str(exc)) from None


def _audit_user(user_id: str | None) -> int | None:
    return int(user_id) if user_id and str(user_id).isdigit() else None


async def _audit(db: AsyncSession, tenant_id: int, action: str, entity_type: str, entity_id: int | str, user_id: str | None,
                 context: dict) -> None:
    """Configuration audit. Never receives a password; ``context`` holds names of what changed, ids and statuses only."""
    await write_audit_event(
        db, tenant_id=int(tenant_id), module="email", entity_type=entity_type, entity_id=entity_id, action=action, source="api",
        actor_user_id=_audit_user(user_id), context_json={"tenant_id": int(tenant_id), **context}, visibility="admin_sensitive", best_effort=True,
    )


# ---------------------------------------------------------------- mailboxes

async def list_mailboxes(tenant_db: AsyncSession, tenant_id: int) -> list[TenantCompanyMailbox]:
    return list((await tenant_db.scalars(
        select(TenantCompanyMailbox).where(TenantCompanyMailbox.tenant_id == int(tenant_id)).order_by(TenantCompanyMailbox.sender_email)
    )).all())


async def get_mailbox(tenant_db: AsyncSession, tenant_id: int, mailbox_id: int, *, lock: bool = False) -> TenantCompanyMailbox:
    query = select(TenantCompanyMailbox).where(TenantCompanyMailbox.id == int(mailbox_id), TenantCompanyMailbox.tenant_id == int(tenant_id))
    query = query.with_for_update() if lock else query
    row = await tenant_db.scalar(query.execution_options(populate_existing=True))  # always the stored values, never a cached copy
    if row is None:
        raise MailboxNotFound("Mailbox not found.")
    return row


async def _store_password(platform_db: AsyncSession, tenant_id: int, existing_ref: str | None, password: str) -> tuple[str | None, bytes | None]:
    """Write the encrypted password. Returns (new_ref when a new secret was created, previous payload when replaced in place)."""
    payload = encrypt_secret(json.dumps({"smtp_password": password}))
    secret = await _secret_row(platform_db, tenant_id, existing_ref)
    if secret:
        previous = secret.encrypted_payload
        secret.encrypted_payload = payload
        await platform_db.commit()
        return None, previous
    ref = generate_credential_ref()
    platform_db.add(TenantIntegrationSecret(tenant_id=int(tenant_id), integration_type=INTEGRATION_TYPE, provider="smtp",
                                            credential_ref=ref, encrypted_payload=payload))
    await platform_db.commit()
    return ref, None


async def _undo_password(platform_db: AsyncSession, tenant_id: int, existing_ref: str | None, new_ref: str | None, previous: bytes | None) -> None:
    """The company row could not be saved: put the secret store back the way it was."""
    try:
        if new_ref:
            orphan = await _secret_row(platform_db, tenant_id, new_ref)
            if orphan:
                await platform_db.delete(orphan)
        elif previous is not None:
            secret = await _secret_row(platform_db, tenant_id, existing_ref)
            if secret:
                secret.encrypted_payload = previous
        await platform_db.commit()
    except Exception:
        logger.exception("company_email_secret_undo_failed tenant_id=%s", tenant_id)


async def save_mailbox(
    tenant_db: AsyncSession, platform_db: AsyncSession, *, tenant_id: int, user_id: str | None, mailbox_id: int | None,
    sender_name: str | None, sender_email: str, description: str | None, smtp_host: str, smtp_port: int, smtp_username: str,
    encryption: str, smtp_password: str | None, expected_version: int | None = None,
) -> TenantCompanyMailbox:
    """Create (``mailbox_id`` None) or update one mailbox. A blank password keeps the stored one. Any delivery-relevant
    change (sender email, server, port, username, encryption, password) raises ``config_version``, so the mailbox must be
    tested again before it can send. A new mailbox starts inactive."""
    tenant_id = int(tenant_id)
    sender_email, smtp_host, smtp_username = _clean(sender_email), _clean(smtp_host).rstrip("."), _clean(smtp_username)
    encryption, sender_name, description = _clean(encryption).lower(), _clean(sender_name) or None, _clean(description) or None
    _validate(sender_name=sender_name, sender_email=sender_email, smtp_host=smtp_host, smtp_port=smtp_port,
              smtp_username=smtp_username, encryption=encryption, description=description)
    password = smtp_password or None
    values = dict(sender_email=sender_email, smtp_host=smtp_host, smtp_port=int(smtp_port), smtp_username=smtp_username, encryption=encryption)

    row = await get_mailbox(tenant_db, tenant_id, mailbox_id, lock=True) if mailbox_id is not None else None
    if row is None and not password:
        raise MailboxInvalid("SMTP password is required.")
    if row is not None and expected_version is not None and int(expected_version) != row.config_version:
        await tenant_db.rollback()
        raise MailboxVersionConflict("This mailbox was changed by someone else. Reload it and try again.")

    new_ref, previous = None, None
    existing_ref = row.credential_ref if row else None
    if password:
        new_ref, previous = await _store_password(platform_db, tenant_id, existing_ref, password)
    try:
        if row is None:
            row = TenantCompanyMailbox(tenant_id=tenant_id, credential_ref=new_ref, status=STATUS_NOT_TESTED, is_active=False,
                                       config_version=1, sender_name=sender_name, description=description,
                                       provider=guess_provider(smtp_host), updated_by_user_id=user_id, **values)
            tenant_db.add(row)
            action, changed = "mailbox_created", sorted(values) + (["password"] if password else [])
        else:
            changed = [f for f in _DELIVERY_FIELDS if getattr(row, f) != values[f]] + (["password"] if password else [])
            for field, value in values.items():
                setattr(row, field, value)
            row.sender_name, row.description, row.provider, row.updated_by_user_id = sender_name, description, guess_provider(smtp_host), user_id
            if new_ref:
                row.credential_ref = new_ref
            if changed:
                row.config_version += 1
                row.status, row.last_test_error = STATUS_NOT_TESTED, None
            action = "mailbox_updated"
        await tenant_db.flush()
        await _audit(tenant_db, tenant_id, action, "company_mailbox", row.id, user_id,
                     {"mailbox_id": row.id, "sender_email": row.sender_email, "changed": changed, "config_version": row.config_version})
        await tenant_db.commit()
    except Exception as exc:
        await tenant_db.rollback()
        if password:
            await _undo_password(platform_db, tenant_id, existing_ref, new_ref, previous)
        if "uq_tenant_company_mailboxes_tenant_email" in str(exc):
            raise MailboxInvalid("This company already has a mailbox with that email address.") from None
        raise
    await tenant_db.refresh(row)
    return row


def friendly_smtp_error(exc: BaseException, row: TenantCompanyMailbox) -> str:
    """A message the admin can act on. Never includes the password or the server's raw reply."""
    if isinstance(exc, tenant_smtp.SmtpEndpointRefused):
        return str(exc)
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "The mail server rejected the username or password."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "The mail server does not allow this mailbox to send as the sender email address."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the test recipient address."
    if isinstance(exc, ssl.SSLCertVerificationError):
        return "The server's security certificate could not be verified for this server name. Check the server name."
    if isinstance(exc, (ssl.SSLError, smtplib.SMTPNotSupportedError)):
        return "The encryption setting does not match this server or port. Try STARTTLS on 587 or SSL/TLS on 465."
    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, TimeoutError, OSError)):
        return f"Could not connect to {row.smtp_host}:{row.smtp_port}. Check the server name, port and encryption."
    return "The mail server did not accept the test message."


def build_message(*, from_name: str | None, from_email: str, to: str, subject: str, body: str, reply_to: str | None = None,
                  attachments: list[tuple[str, bytes, str]] | None = None) -> EmailMessage:
    """One plain-text message, optionally with files (name, bytes, content type). Names are stripped of control characters so no header can be injected."""
    msg = EmailMessage()
    safe_name = "".join(ch for ch in (from_name or "") if ch.isprintable()).strip()
    msg["From"] = formataddr((safe_name, from_email)) if safe_name else from_email
    msg["To"] = to
    msg["Subject"] = "".join(ch for ch in subject if ch.isprintable())
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)
    for name, data, content_type in attachments or []:
        maintype, _, subtype = content_type.partition("/")
        msg.add_attachment(data, maintype=maintype, subtype=subtype or "octet-stream", filename=name)
    return msg


def valid_recipient(to: str) -> str:
    addr = parseaddr(to or "")[1].strip()
    local, _, domain = addr.rpartition("@")
    if not local or "." not in domain or any(ch.isspace() or ch in "<>,;" for ch in to.strip()):
        raise MailboxInvalid("The recipient email address is not valid.")
    return addr


def connection_for(row: TenantCompanyMailbox, password: str) -> tenant_smtp.MailboxConnection:
    return tenant_smtp.MailboxConnection(host=row.smtp_host, port=int(row.smtp_port), username=row.smtp_username,
                                         password=password, encryption=row.encryption)


async def run_test(tenant_db: AsyncSession, platform_db: AsyncSession, *, tenant_id: int, user_id: str | None, mailbox_id: int,
                   recipient: str, expected_version: int | None = None) -> TenantCompanyMailbox:
    """Send a real message from this mailbox to ``recipient``. The mailbox becomes verified only if the server accepted it
    AND its settings are still the ones that were tested (compare-and-set on ``config_version``)."""
    tenant_id = int(tenant_id)
    recipient = valid_recipient(recipient)
    row = await get_mailbox(tenant_db, tenant_id, mailbox_id)
    if expected_version is not None and int(expected_version) != row.config_version:
        raise MailboxVersionConflict("This mailbox was changed. Reload it and test again.")
    tested_version = row.config_version
    password = await load_password(platform_db, row)
    sender = _clean(row.sender_name) or row.sender_email
    ok, error = False, None
    if not password:
        error = "No password is stored. Enter the SMTP password and save."
    else:
        message = build_message(
            from_name=row.sender_name, from_email=row.sender_email, to=recipient, subject="Email test", reply_to=row.sender_email,
            body=(f"This is a test message from {sender}.\n\nIf you can read it, the mailbox {row.sender_email} is working and "
                  "company emails can be sent from it."))
        try:
            await asyncio.get_running_loop().run_in_executor(None, tenant_smtp.send, connection_for(row, password), message)
            ok = True
        except Exception as exc:
            logger.warning("company_email_test_failed tenant_id=%s mailbox_id=%s error=%s", tenant_id, mailbox_id, type(exc).__name__)
            error = friendly_smtp_error(exc, row)
    now = datetime.now(timezone.utc)
    values = dict(status=STATUS_READY if ok else STATUS_FAILED, last_tested_at=now, last_test_recipient=recipient, last_test_error=error,
                  verified_version=tested_version if ok else None, **({"last_success_at": now} if ok else {}))
    result = await tenant_db.execute(
        update(TenantCompanyMailbox).where(
            TenantCompanyMailbox.id == int(mailbox_id), TenantCompanyMailbox.tenant_id == tenant_id,
            TenantCompanyMailbox.config_version == tested_version,
        ).values(**values).execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:  # changed while the test was running: the result belongs to settings that no longer exist
        await tenant_db.rollback()
        raise MailboxVersionConflict("The mailbox was changed while it was being tested. Test it again.")
    await _audit(tenant_db, tenant_id, "mailbox_test_passed" if ok else "mailbox_test_failed", "company_mailbox", mailbox_id, user_id,
                 {"mailbox_id": int(mailbox_id), "config_version": tested_version, "recipient_domain": recipient.rpartition("@")[2]})
    await tenant_db.commit()
    return await get_mailbox(tenant_db, tenant_id, mailbox_id)


async def set_active(tenant_db: AsyncSession, *, tenant_id: int, user_id: str | None, mailbox_id: int, active: bool) -> TenantCompanyMailbox:
    """Activate (only a mailbox whose current settings passed a test) or disable. Other mailboxes are not touched."""
    row = await get_mailbox(tenant_db, tenant_id, mailbox_id, lock=True)
    if active and not row.verified:
        await tenant_db.rollback()
        raise MailboxInvalid("Send a test email that arrives before activating this mailbox.")
    if row.is_active != active:
        row.is_active, row.updated_by_user_id = active, user_id
        await _audit(tenant_db, tenant_id, "mailbox_activated" if active else "mailbox_disabled", "company_mailbox", row.id, user_id,
                     {"mailbox_id": row.id, "sender_email": row.sender_email})
    await tenant_db.commit()
    await tenant_db.refresh(row)
    return row


# ---------------------------------------------------------------- module mapping

async def get_mappings(tenant_db: AsyncSession, tenant_id: int) -> dict[str, int]:
    rows = (await tenant_db.scalars(select(TenantCompanyEmailMapping).where(TenantCompanyEmailMapping.tenant_id == int(tenant_id)))).all()
    return {r.purpose: int(r.mailbox_id) for r in rows}


async def set_mappings(tenant_db: AsyncSession, *, tenant_id: int, user_id: str | None, assignments: dict[str, int | None]) -> dict[str, int]:
    """Assign a mailbox (or none) to each purpose given. Purposes not mentioned are left as they are."""
    tenant_id = int(tenant_id)
    unknown = sorted(set(assignments) - set(PURPOSES))
    if unknown:
        raise MailboxInvalid("Unknown module: " + ", ".join(unknown))
    wanted = {int(v) for v in assignments.values() if v is not None}
    if wanted:
        found = set((await tenant_db.scalars(select(TenantCompanyMailbox.id).where(
            TenantCompanyMailbox.tenant_id == tenant_id, TenantCompanyMailbox.id.in_(wanted)))).all())
        if found != wanted:
            raise MailboxNotFound("Mailbox not found.")
    current = {r.purpose: r for r in (await tenant_db.scalars(select(TenantCompanyEmailMapping).where(
        TenantCompanyEmailMapping.tenant_id == tenant_id))).all()}
    changes: dict[str, int | None] = {}
    for purpose, mailbox_id in assignments.items():
        existing = current.get(purpose)
        if mailbox_id is None and existing is not None:
            await tenant_db.delete(existing)
            changes[purpose] = None
        elif mailbox_id is not None and existing is None:
            tenant_db.add(TenantCompanyEmailMapping(tenant_id=tenant_id, purpose=purpose, mailbox_id=int(mailbox_id), updated_by_user_id=user_id))
            changes[purpose] = int(mailbox_id)
        elif mailbox_id is not None and existing is not None and int(existing.mailbox_id) != int(mailbox_id):
            existing.mailbox_id, existing.updated_by_user_id = int(mailbox_id), user_id
            changes[purpose] = int(mailbox_id)
    if changes:
        await tenant_db.flush()
        await _audit(tenant_db, tenant_id, "mapping_changed", "company_email_mapping", "mappings", user_id, {"changes": changes})
    await tenant_db.commit()
    return await get_mappings(tenant_db, tenant_id)


# ---------------------------------------------------------------- who may use a mailbox (People)

def person_is_current(person: Person, today: date | None = None) -> bool:
    """An employee who is active and not past a termination date. Used at send time, so access ends the day they leave
    even if nobody revoked it by hand."""
    today = today or datetime.now(timezone.utc).date()
    return person.status == "ACTIVE" and (person.termination_date is None or person.termination_date > today)


async def _person(tenant_db: AsyncSession, tenant_id: int, person_id: int) -> Person:
    person = await tenant_db.scalar(select(Person).where(Person.tenant_id == int(tenant_id), Person.id == int(person_id)))
    if person is None:
        raise MailboxNotFound("Person not found.")
    return person


async def grant_access(tenant_db: AsyncSession, *, tenant_id: int, user_id: str | None, mailbox_id: int, person_id: int) -> TenantCompanyMailboxAccess:
    await get_mailbox(tenant_db, tenant_id, mailbox_id)
    person = await _person(tenant_db, tenant_id, person_id)
    if not person_is_current(person):
        raise MailboxInvalid("This person is not an active employee.")
    existing = await tenant_db.scalar(select(TenantCompanyMailboxAccess).where(
        TenantCompanyMailboxAccess.tenant_id == int(tenant_id), TenantCompanyMailboxAccess.mailbox_id == int(mailbox_id),
        TenantCompanyMailboxAccess.person_id == int(person_id), TenantCompanyMailboxAccess.revoked_at.is_(None)))
    if existing:
        return existing
    grant = TenantCompanyMailboxAccess(tenant_id=int(tenant_id), mailbox_id=int(mailbox_id), person_id=int(person_id), granted_by_user_id=user_id)
    tenant_db.add(grant)
    await tenant_db.flush()
    await _audit(tenant_db, tenant_id, "mailbox_access_granted", "company_mailbox", mailbox_id, user_id,
                 {"mailbox_id": int(mailbox_id), "person_id": int(person_id)})
    await tenant_db.commit()
    return grant


async def revoke_access(tenant_db: AsyncSession, *, tenant_id: int, user_id: str | None, mailbox_id: int, person_id: int,
                        reason: str = "admin") -> bool:
    await get_mailbox(tenant_db, tenant_id, mailbox_id)
    result = await tenant_db.execute(update(TenantCompanyMailboxAccess).where(
        TenantCompanyMailboxAccess.tenant_id == int(tenant_id), TenantCompanyMailboxAccess.mailbox_id == int(mailbox_id),
        TenantCompanyMailboxAccess.person_id == int(person_id), TenantCompanyMailboxAccess.revoked_at.is_(None),
    ).values(revoked_at=datetime.now(timezone.utc), revoked_by_user_id=user_id, revoke_reason=reason).execution_options(synchronize_session=False))
    if result.rowcount:
        await _audit(tenant_db, tenant_id, "mailbox_access_revoked", "company_mailbox", mailbox_id, user_id,
                     {"mailbox_id": int(mailbox_id), "person_id": int(person_id), "reason": reason})
    await tenant_db.commit()
    return bool(result.rowcount)


async def revoke_all_for_person(tenant_db: AsyncSession, *, tenant_id: int, user_id: str | None, person_id: int, reason: str = "terminated") -> int:
    """Call when an employee leaves. Only this person's grants end; the shared mailboxes and everyone else's access stay."""
    result = await tenant_db.execute(update(TenantCompanyMailboxAccess).where(
        TenantCompanyMailboxAccess.tenant_id == int(tenant_id), TenantCompanyMailboxAccess.person_id == int(person_id),
        TenantCompanyMailboxAccess.revoked_at.is_(None),
    ).values(revoked_at=datetime.now(timezone.utc), revoked_by_user_id=user_id, revoke_reason=reason).execution_options(synchronize_session=False))
    if result.rowcount:
        await _audit(tenant_db, tenant_id, "mailbox_access_revoked_all", "person", person_id, user_id,
                     {"person_id": int(person_id), "revoked": int(result.rowcount), "reason": reason})
    await tenant_db.commit()
    return int(result.rowcount)


async def list_access(tenant_db: AsyncSession, tenant_id: int, mailbox_id: int) -> list[tuple[TenantCompanyMailboxAccess, Person]]:
    await get_mailbox(tenant_db, tenant_id, mailbox_id)
    rows = await tenant_db.execute(
        select(TenantCompanyMailboxAccess, Person).join(Person, (Person.tenant_id == TenantCompanyMailboxAccess.tenant_id) & (Person.id == TenantCompanyMailboxAccess.person_id))
        .where(TenantCompanyMailboxAccess.tenant_id == int(tenant_id), TenantCompanyMailboxAccess.mailbox_id == int(mailbox_id),
               TenantCompanyMailboxAccess.revoked_at.is_(None)).order_by(Person.last_name, Person.first_name))
    return [(a, p) for a, p in rows.all()]


async def list_person_access(tenant_db: AsyncSession, tenant_id: int, person_id: int) -> list[TenantCompanyMailbox]:
    await _person(tenant_db, tenant_id, person_id)
    return list((await tenant_db.scalars(
        select(TenantCompanyMailbox).join(TenantCompanyMailboxAccess, (TenantCompanyMailboxAccess.mailbox_id == TenantCompanyMailbox.id) & (TenantCompanyMailboxAccess.tenant_id == TenantCompanyMailbox.tenant_id))
        .where(TenantCompanyMailbox.tenant_id == int(tenant_id), TenantCompanyMailboxAccess.person_id == int(person_id),
               TenantCompanyMailboxAccess.revoked_at.is_(None)).order_by(TenantCompanyMailbox.sender_email))).all())
