"""
Simple SMTP email utilities for TruckERP.

Reads configuration from environment variables:
- SMTP_HOST
- SMTP_PORT
- SMTP_USERNAME
- SMTP_PASSWORD
- SMTP_FROM_ADDRESS
- SMTP_USE_TLS (default true): use STARTTLS when connecting via SMTP
- SMTP_USE_SSL (default false): use SMTP_SSL (port 465); when true, starttls() is not used
- PUBLIC_WEB_BASE_URL (default https://truckerp.me): base for Terms/Privacy/Preferences links in footer
- SUPPORT_EMAIL: support contact in footer (falls back to SMTP_FROM_ADDRESS then support@truckerp.me)

Optional alert recipient:
- SIGNUP_ALERT_RECIPIENT (defaults to SMTP_FROM_ADDRESS)
"""
from __future__ import annotations

import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from typing import Optional

logger = logging.getLogger(__name__)


def _get_bool_env(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y", "on"}


def _get_env_stripped(name: str) -> Optional[str]:
    """Get env var and strip whitespace/newlines (SSM/jq often append newlines)."""
    v = os.getenv(name)
    return v.strip() if v else None


class SMTPConfig:
    def __init__(self) -> None:
        self.host: Optional[str] = _get_env_stripped("SMTP_HOST")
        self.port: int = int((os.getenv("SMTP_PORT") or "587").strip())
        self.username: Optional[str] = _get_env_stripped("SMTP_USERNAME")
        self.password: Optional[str] = _get_env_stripped("SMTP_PASSWORD")
        self.from_address: Optional[str] = _get_env_stripped("SMTP_FROM_ADDRESS")
        self.from_name: Optional[str] = None
        self.use_tls: bool = _get_bool_env("SMTP_USE_TLS", True)
        self.use_ssl: bool = _get_bool_env("SMTP_USE_SSL", False)

    def validate_basic(self) -> None:
        if not self.host:
            raise RuntimeError("SMTP_HOST is not set")
        if not self.from_address:
            raise RuntimeError("SMTP_FROM_ADDRESS is not set")


_config = SMTPConfig()


class CompanyMailNotConfigured(RuntimeError):
    """The company's own mailbox is not configured. Company mail never falls back to the system sender."""


class CompanySMTPConfig(SMTPConfig):
    """The company's own mailbox (compensation notices, offers, ...), read from COMPANY_SMTP_* (SSM, same path as the
    system SMTP_* values). Independent of the system sender (AWS SES, OTP and security mail), which it never touches.
    COMPANY_SMTP_ENCRYPTION: starttls (default), ssl or none. COMPANY_SMTP_TENANT_IDS lists the companies (tenant ids)
    that may send from this mailbox: the SSM path is shared by every company the API serves, so no other company can
    send as this mailbox. Later this comes from Company Settings per tenant."""

    def __init__(self) -> None:  # noqa: D107 (deliberately not calling the system __init__)
        self.host = _get_env_stripped("COMPANY_SMTP_HOST")
        self.port = int((os.getenv("COMPANY_SMTP_PORT") or "587").strip())
        self.username = _get_env_stripped("COMPANY_SMTP_USERNAME")
        self.password = _get_env_stripped("COMPANY_SMTP_PASSWORD")
        self.from_address = _get_env_stripped("COMPANY_SMTP_FROM_ADDRESS")
        self.from_name = _get_env_stripped("COMPANY_SMTP_FROM_NAME")
        self.tenant_ids = {int(x) for x in (_get_env_stripped("COMPANY_SMTP_TENANT_IDS") or "").replace(" ", "").split(",") if x.isdigit()}
        encryption = (_get_env_stripped("COMPANY_SMTP_ENCRYPTION") or "starttls").lower()
        self.use_ssl = encryption == "ssl"
        self.use_tls = encryption == "starttls"

    def validate_basic(self) -> None:
        missing = [name for name, value in (("COMPANY_SMTP_HOST", self.host), ("COMPANY_SMTP_USERNAME", self.username),
                                            ("COMPANY_SMTP_PASSWORD", self.password),
                                            ("COMPANY_SMTP_FROM_ADDRESS", self.from_address),
                                            ("COMPANY_SMTP_TENANT_IDS", self.tenant_ids)) if not value]
        if missing:
            raise CompanyMailNotConfigured("Company email is not configured: " + ", ".join(missing))


def company_mail_configured(tenant_id: int | None = None) -> bool:
    try:
        config = CompanySMTPConfig()
        config.validate_basic()
    except CompanyMailNotConfigured:
        return False
    return tenant_id is None or int(tenant_id) in config.tenant_ids


def _public_url(path: str) -> str:
    base = (os.getenv("PUBLIC_WEB_BASE_URL") or "https://truckerp.me").rstrip("/")
    p = path if path.startswith("/") else f"/{path}"
    return f"{base}{p}"


def _email_footer(category: str) -> str:
    support = os.getenv("SUPPORT_EMAIL") or _config.from_address or "support@truckerp.me"
    lines = [
        "",
        "---",
        f"Terms: {_public_url('/terms')}",
        f"Privacy: {_public_url('/privacy')}",
        f"Support: {support}",
    ]
    if category != "required":
        lines.append(f"Manage email preferences: {_public_url('/email/preferences')}")
    else:
        lines.append("This is a required service email related to your TruckERP account.")
    return "\n".join(lines)


def _validate_recipient(to: str) -> None:
    _, addr = parseaddr(to)
    if not addr or "@" not in addr:
        raise ValueError("Invalid recipient email address")


def _send_email_sync(
    to: str, subject: str, body: str, from_address: Optional[str] = None, category: str = "required",
    config: Optional[SMTPConfig] = None, footer: bool = True,
) -> None:
    _config = config or globals()["_config"]  # the system sender unless a configuration is given
    _config.validate_basic()
    # Log which env source is used and credential lengths (never log secret values)
    logger.info(
        "SMTP config: source=%s, SMTP_USERNAME len=%s, SMTP_PASSWORD len=%s, host=%s",
        os.getenv("SMTP_CONFIG_SOURCE", "env"),
        len(_config.username or ""),
        len(_config.password or ""),
        _config.host,
    )
    _validate_recipient(to)

    from_addr = from_address or _config.from_address
    if not from_addr:
        raise RuntimeError("From address is not configured")
    if _config.from_name:
        from_addr = formataddr((_config.from_name, from_addr))

    full_body = body + _email_footer(category) if footer else body

    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(full_body)

    try:
        if _config.use_ssl:
            with smtplib.SMTP_SSL(_config.host, _config.port, timeout=10) as client:
                if _config.username and _config.password:
                    client.login(_config.username, _config.password)
                client.send_message(msg)
        else:
            with smtplib.SMTP(_config.host, _config.port, timeout=10) as client:
                if _config.use_tls:
                    client.starttls()
                if _config.username and _config.password:
                    client.login(_config.username, _config.password)
                client.send_message(msg)
    except Exception as exc:
        logger.error(
            "SMTP send failed (host=%s, port=%s, use_tls=%s, use_ssl=%s): %s",
            _config.host,
            _config.port,
            _config.use_tls,
            _config.use_ssl,
            exc,
        )
        raise


async def send_email(
    to: str,
    subject: str,
    body: str,
    *,
    from_address: Optional[str] = None,
    category: str = "required",
) -> None:
    """Send a plain-text email. category: 'required' (no preferences link), 'operational' or 'product' (include preferences link)."""
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _send_email_sync, to, subject, body, from_address, category)


async def send_company_email(to: str, subject: str, body: str, *, tenant_id: int) -> None:
    """Company business mail (compensation notices, employment offers, ...) from the company's own mailbox. Raises
    CompanyMailNotConfigured when it is not set up, or not enabled for this company (tenant): it never falls back to
    the system noreply sender. No TruckERP footer: the message is the company's own."""
    config = CompanySMTPConfig()
    config.validate_basic()
    if int(tenant_id) not in config.tenant_ids:
        raise CompanyMailNotConfigured("Company email is not enabled for this company")
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _send_email_sync, to, subject, body, None, "required", config, False)


async def send_otp_email(to: str, otp: str) -> None:
    subject = "Your TruckERP verification code"
    body = (
        f"Your TruckERP verification code is: {otp}\n\n"
        "This code will expire in 10 minutes. If you did not request this code, you can ignore this email."
    )
    await send_email(to=to, subject=subject, body=body)


async def send_otp_email_for_purpose(to: str, otp: str, *, purpose: str) -> None:
    """
    Same transport as send_otp_email; only subject/body differ by OTP purpose.
    Signup copy must stay on send_otp_email — use purpose 'login_step_up' for workspace sign-in step-up.
    """
    if purpose == "login_step_up":
        subject = "Your TruckERP sign-in verification code"
        body = (
            f"Your sign-in verification code is: {otp}\n\n"
            "This code expires in 10 minutes. If you did not try to sign in to this workspace, ignore this email."
        )
        await send_email(to=to, subject=subject, body=body, category="required")
        return
    await send_otp_email(to, otp)


async def send_workspace_intake_owner_sign_in_links_email(*, to: str, login_urls: list[str]) -> None:
    """Email existing workspace owner their company sign-in URL(s) — never shown on the public intake form."""
    urls = [u.strip() for u in login_urls if (u or "").strip()]
    if not urls:
        return
    subject = "Your TruckERP company sign-in link"
    lines = [
        "Hi,",
        "",
        "You already have a TruckERP company on file. Use the link below to sign in to your company workspace.",
        "Company sign-in is not available on truckerp.me — use your company web address only.",
        "",
    ]
    lines.extend(urls)
    lines.extend(["", "If you did not request this, you can ignore this email."])
    await send_email(to=to, subject=subject, body="\n".join(lines), category="required")


async def send_workspace_intake_continue_email(*, to: str, continue_url: str) -> None:
    """One-time link to open full workspace signup (expires in 24 hours per intake row)."""
    subject = "Continue creating your TruckERP workspace"
    body_lines = [
        "Hi,",
        "",
        "Thanks for your interest in TruckERP. Use the link below to continue setting up your workspace.",
        "This link expires in 24 hours and can only be used once.",
        "",
        continue_url,
        "",
        "If you did not request this, you can ignore this email.",
    ]
    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body, category="required")


async def send_dl_capture_link_email(*, to: str, capture_link: str) -> None:
    """Email the restricted phone DL capture URL. Caller must not log the URL or token."""
    subject = "Your driver licence capture link – TruckERP"
    body_lines = [
        "Hi,",
        "",
        "Use this link on your phone to photograph both sides of your driver licence.",
        "This capture link is separate from your application and expires in 24 hours.",
        "",
        capture_link,
        "",
        "If you didn't expect this email, you can ignore it.",
    ]
    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body)


async def send_onboarding_invite_email(*, to: str, invite_link: str) -> None:
    """Sends the driver onboarding invite link to the given email address."""
    subject = "Your driver onboarding link – TruckERP"
    body_lines = [
        "Hi,",
        "",
        "You've been invited to complete driver onboarding.",
        "",
        "Open this link to get started (it expires in 7 days):",
        "",
        invite_link,
        "",
        "If you didn't expect this email, you can ignore it.",
    ]
    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body)


async def send_onboarding_document_request_email(*, to: str, subject: str, body: str) -> None:
    """Admin-composed document request / reminder (single combined message)."""
    await send_email(to=to, subject=subject.strip()[:500], body=body)


async def send_signup_failure_alert(
    *,
    first_name: Optional[str],
    last_name: Optional[str],
    email: Optional[str],
    phone: Optional[str],
    company_name: Optional[str],
    slug: Optional[str],
    error_message: str,
) -> None:
    """
    Best-effort alert when a signup fails unexpectedly so ops can follow up.
    """
    recipient = os.getenv("SIGNUP_ALERT_RECIPIENT") or _config.from_address
    if not recipient:
        raise RuntimeError("SIGNUP_ALERT_RECIPIENT or SMTP_FROM_ADDRESS must be configured for alerts")

    subject = f"Signup failed: {company_name or slug or email or 'unknown applicant'}"
    body_lines = [
        "A signup attempt failed.",
        "",
        f"Name: {(first_name or '').strip()} {(last_name or '').strip()}".strip(),
        f"Email: {email or 'N/A'}",
        f"Phone: {phone or 'N/A'}",
        f"Company: {company_name or 'N/A'}",
        f"Slug: {slug or 'N/A'}",
        "",
        f"Error: {error_message}",
    ]
    body = "\n".join(body_lines)

    try:
        await send_email(to=recipient, subject=subject, body=body)
    except Exception as exc:
        # Let caller decide how to react; avoid leaking credentials
        logger.warning("send_signup_failure_alert failed to deliver: %s", exc)


async def send_password_reset_email(
    *,
    to: str,
    reset_link: str,
    expires_minutes: int = 60,
) -> None:
    """
    Sends a password reset email with a one-time link.
    """
    subject = "Reset your TruckERP password"
    body_lines = [
        "Hi,",
        "",
        "We received a request to reset the password for your TruckERP account.",
        "",
        "Click the link below to set a new password (this link expires in about {} minutes):".format(expires_minutes),
        "",
        reset_link,
        "",
        "If you didn't request this, you can safely ignore this email. Your password will not be changed.",
    ]
    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body)


async def send_user_invite_email(
    *,
    to: str,
    workspace_name: str,
    workspace_slug: str,
    invite_link: str,
    expires_hours: int = 24,
) -> None:
    """Send invite email when tenant admin invites a user to join workspace."""
    subject = f"You've been invited to join {workspace_name}"
    body_lines = [
        "Hi,",
        "",
        f"You've been invited to join {workspace_name} on TruckERP.",
        "",
        "Click the link below to set your password and get started (this link expires in {} hours):".format(expires_hours),
        "",
        invite_link,
        "",
        "If you didn't expect this invite, you can ignore this email.",
    ]
    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body)


async def send_signup_welcome_email(
    *,
    to: str,
    company_name: str,
    slug: str,
    login_url: str,
    support_email: Optional[str] = None,
) -> None:
    """
    Sends a post-verification email with login instructions and workspace URL.
    """
    subject = "Your TruckERP workspace is ready"
    body_lines = [
        "Hi there,",
        "",
        f"Your workspace for {company_name} has been created.",
        "",
        "You can access it anytime at:",
        f"{login_url}",
        f"(Workspace slug: {slug})",
        "",
        "If this is your first time logging in, we’ll ask you to complete your company profile before you can use the dashboard.",
        "",
        "If you didn’t request this, you can ignore this email.",
    ]
    if support_email:
        body_lines.extend(["", f"Need help? Contact us at {support_email}."])

    body = "\n".join(body_lines)
    await send_email(to=to, subject=subject, body=body)
