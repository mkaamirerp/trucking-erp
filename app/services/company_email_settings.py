"""Company email settings: each company's own outgoing mailbox (owner 2026-12-12).

The company enters its sender, SMTP server and password in its own settings and runs a test. Only a mailbox whose test
passed on the exact settings now saved (status READY) can send. Business mail (compensation notices, offers, ...) uses
it; the platform's system sender (OTP, password reset) is separate and is never a fallback. Isolation: the row lives in
the company's own database, the password in the platform secret store under the same tenant id, and every lookup is by
the tenant id, so one company can never send as another's mailbox.
"""
from __future__ import annotations

import asyncio
import json
import logging
import smtplib
import ssl
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_integration import TenantIntegrationSecret
from app.models.tenant_company_email import (
    ENCRYPTIONS, STATUS_FAILED, STATUS_NOT_TESTED, STATUS_READY, TenantCompanyEmail,
)
from app.utils.email import CompanyMailNotConfigured, CompanySMTPConfig, _send_email_sync, _validate_recipient
from app.utils.encryption import decrypt_secret, encrypt_secret, generate_credential_ref

logger = logging.getLogger(__name__)

INTEGRATION_TYPE = "company_email"
_CONNECTIVITY_FIELDS = ("sender_email", "smtp_host", "smtp_port", "smtp_username", "encryption")


class CompanyEmailInvalid(ValueError):
    """The settings entered are not usable (message is safe to show the admin)."""


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _validate(*, sender_name: str | None, sender_email: str, smtp_host: str, smtp_port: int, smtp_username: str, encryption: str) -> None:
    local, _, domain = sender_email.rpartition("@")
    if not local or "." not in domain or any(ch.isspace() or ch in "<>,;" for ch in sender_email):
        raise CompanyEmailInvalid("Sender email address is not valid.")
    if any(ch in (sender_name or "") for ch in "\r\n"):
        raise CompanyEmailInvalid("Sender name cannot contain line breaks.")
    if not smtp_host or any(ch.isspace() for ch in smtp_host):
        raise CompanyEmailInvalid("SMTP server is required (for example smtp.example.com).")
    if not (1 <= int(smtp_port) <= 65535):
        raise CompanyEmailInvalid("SMTP port must be between 1 and 65535.")
    if not smtp_username:
        raise CompanyEmailInvalid("SMTP username is required.")
    if encryption not in ENCRYPTIONS:
        raise CompanyEmailInvalid("Encryption must be starttls, ssl or none.")


async def get_settings(tenant_db: AsyncSession, tenant_id: int) -> TenantCompanyEmail | None:
    return await tenant_db.scalar(select(TenantCompanyEmail).where(TenantCompanyEmail.tenant_id == int(tenant_id)).limit(1))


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


async def load_password(platform_db: AsyncSession, row: TenantCompanyEmail) -> str | None:
    secret = await _secret_row(platform_db, int(row.tenant_id), row.credential_ref)
    if not secret:
        return None
    try:
        return json.loads(decrypt_secret(secret.encrypted_payload).decode("utf-8")).get("smtp_password") or None
    except Exception:
        logger.error("company_email_secret_unreadable tenant_id=%s", row.tenant_id)
        return None


def _config_for(row: TenantCompanyEmail, password: str) -> CompanySMTPConfig:
    return CompanySMTPConfig(
        host=row.smtp_host, port=int(row.smtp_port), username=row.smtp_username, password=password,
        from_address=row.sender_email, from_name=_clean(row.sender_name) or None, encryption=row.encryption,
    )


async def save_settings(
    tenant_db: AsyncSession, platform_db: AsyncSession, *, tenant_id: int, user_id: str | None,
    sender_name: str | None, sender_email: str, smtp_host: str, smtp_port: int, smtp_username: str,
    encryption: str, smtp_password: str | None,
) -> TenantCompanyEmail:
    """Create or update this company's mailbox. A blank password keeps the stored one. Any change that could affect
    delivery (sender, server, port, username, encryption, password) puts the mailbox back to NOT_TESTED."""
    tenant_id = int(tenant_id)
    sender_email, smtp_host, smtp_username = _clean(sender_email), _clean(smtp_host), _clean(smtp_username)
    encryption = _clean(encryption).lower()
    _validate(sender_name=sender_name, sender_email=sender_email, smtp_host=smtp_host, smtp_port=smtp_port, smtp_username=smtp_username, encryption=encryption)
    row = await get_settings(tenant_db, tenant_id)
    password = smtp_password or None
    if row is None and not password:
        raise CompanyEmailInvalid("SMTP password is required.")

    new_ref: str | None = None
    if password:
        payload = encrypt_secret(json.dumps({"smtp_password": password}))
        secret = await _secret_row(platform_db, tenant_id, row.credential_ref if row else None)
        if secret:
            secret.encrypted_payload = payload
        else:
            new_ref = generate_credential_ref()
            platform_db.add(TenantIntegrationSecret(
                tenant_id=tenant_id, integration_type=INTEGRATION_TYPE, provider="smtp",
                credential_ref=new_ref, encrypted_payload=payload,
            ))
        await platform_db.commit()

    try:
        new_values = dict(sender_email=sender_email, smtp_host=smtp_host, smtp_port=int(smtp_port),
                          smtp_username=smtp_username, encryption=encryption)
        if row is None:
            row = TenantCompanyEmail(tenant_id=tenant_id, credential_ref=new_ref, status=STATUS_NOT_TESTED,
                                     sender_name=_clean(sender_name) or None, updated_by_user_id=user_id, **new_values)
            tenant_db.add(row)
        else:
            changed = bool(password) or any(getattr(row, f) != new_values[f] for f in _CONNECTIVITY_FIELDS)
            for field, value in new_values.items():
                setattr(row, field, value)
            row.sender_name = _clean(sender_name) or None
            row.updated_by_user_id = user_id
            if new_ref:
                row.credential_ref = new_ref
            if changed:
                row.status, row.last_tested_at, row.last_test_recipient, row.last_test_error = STATUS_NOT_TESTED, None, None, None
        await tenant_db.commit()
    except Exception:
        await tenant_db.rollback()
        if new_ref:  # the company row never pointed at this secret: remove the orphan
            orphan = await _secret_row(platform_db, tenant_id, new_ref)
            if orphan:
                await platform_db.delete(orphan)
                await platform_db.commit()
        raise
    await tenant_db.refresh(row)
    return row


def friendly_smtp_error(exc: BaseException, row: TenantCompanyEmail) -> str:
    """A message the admin can act on. Never includes the password or the server's raw reply."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "The mail server rejected the username or password."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "The mail server does not allow this mailbox to send as the sender email address."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the test recipient address."
    if isinstance(exc, ssl.SSLError) or isinstance(exc, smtplib.SMTPNotSupportedError):
        return "The encryption setting does not match this server or port. Try STARTTLS on 587 or SSL on 465."
    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, TimeoutError, OSError)):
        return f"Could not connect to {row.smtp_host}:{row.smtp_port}. Check the server name, port and encryption."
    if isinstance(exc, ValueError):
        return "The test recipient address is not valid."
    return "The mail server did not accept the test message."


async def run_test(tenant_db: AsyncSession, platform_db: AsyncSession, *, tenant_id: int, recipient: str) -> TenantCompanyEmail:
    """Send a real message from the saved mailbox to ``recipient``. READY only if the server accepted it."""
    row = await get_settings(tenant_db, tenant_id)
    if row is None:
        raise CompanyEmailInvalid("Save the email settings first.")
    recipient = _clean(recipient)
    _validate_recipient(recipient)
    password = await load_password(platform_db, row)
    row.last_tested_at = datetime.now(timezone.utc)
    row.last_test_recipient = recipient
    if not password:
        row.status, row.last_test_error = STATUS_FAILED, "No password is stored. Enter the SMTP password and save."
        await tenant_db.commit()
        return row
    sender = _clean(row.sender_name) or row.sender_email
    body = (f"This is a test message from {sender}.\n\n"
            f"If you can read it, this mailbox ({row.sender_email}) is working and your company's emails "
            "(offers, compensation notices) will be sent from it.")
    try:
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, _send_email_sync, recipient, "Email test", body, None, "required", _config_for(row, password), False)
        row.status, row.last_test_error = STATUS_READY, None
    except Exception as exc:
        logger.warning("company_email_test_failed tenant_id=%s error=%s", tenant_id, type(exc).__name__)
        row.status, row.last_test_error = STATUS_FAILED, friendly_smtp_error(exc, row)
    await tenant_db.commit()
    return row


async def load_ready_config(tenant_id: int) -> CompanySMTPConfig:
    """The sending configuration for this company, or CompanyMailNotConfigured: no row, not tested, test failed, or
    changed since the last passed test. Never falls back to the system sender or to another company's mailbox."""
    from app.core.database import AsyncSessionLocal
    from app.deps.tenant_db import open_tenant_session_by_id

    tenant_id = int(tenant_id)
    async for tenant_db in open_tenant_session_by_id(tenant_id):
        row = await get_settings(tenant_db, tenant_id)
        if row is None:
            raise CompanyMailNotConfigured("Company email is not set up. Add it in Settings, Company email.")
        if row.status != STATUS_READY:
            raise CompanyMailNotConfigured("Company email has not passed its test. Run the test in Settings, Company email.")
        async with AsyncSessionLocal() as platform_db:
            password = await load_password(platform_db, row)
        if not password:
            raise CompanyMailNotConfigured("Company email password is missing. Enter it in Settings, Company email.")
        return _config_for(row, password)
    raise CompanyMailNotConfigured("Company email is not available for this company.")
