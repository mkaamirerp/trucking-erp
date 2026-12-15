from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from enum import Enum

from sqlalchemy import CHAR, BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class TenantStatus(str, Enum):
    PENDING = "PENDING"
    PENDING_SETUP = "PENDING_SETUP"
    PROVISIONING = "PROVISIONING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class TenantDBStatus(str, Enum):
    NOT_CREATED = "NOT_CREATED"
    NOT_PROVISIONED = "NOT_PROVISIONED"
    READY = "READY"
    ERROR = "ERROR"


class SubscriptionPlan(str, Enum):
    TRIAL = "TRIAL"
    PAID = "PAID"


class SubscriptionStatus(str, Enum):
    TRIAL_ACTIVE = "TRIAL_ACTIVE"
    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"


class OTPPurpose(str, Enum):
    SIGNUP_EMAIL_VERIFY = "signup_email_verify"
    LOGIN_STEP_UP = "login_step_up"


class ReservedSlug(Base):
    __tablename__ = "reserved_slugs"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(63), nullable=False, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)


class PlatformOwnerProfile(Base):
    """Platform control-plane owner identity. No password or session data."""

    __tablename__ = "platform_owner_profiles"
    __table_args__ = (UniqueConstraint("email_normalized", name="uq_platform_owner_profiles_email_normalized"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    email_normalized: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    address_street: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    address_country: Mapped[str | None] = mapped_column(String(10), nullable=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformTenant(Base):
    __tablename__ = "platform_tenants"
    __table_args__ = (UniqueConstraint("slug", name="uq_platform_tenants_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default=TenantStatus.PROVISIONING.value)
    plan: Mapped[str | None] = mapped_column(String(50), nullable=True)
    modules_json: Mapped[dict | None] = mapped_column("modules_enabled", JSONB, nullable=True)
    privacy_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="standard")
    audit_visibility_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="tenant_support")
    email_provider_type: Mapped[str] = mapped_column(String(50), nullable=False, default="platform_smtp")
    email_last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_last_test_result: Mapped[str | None] = mapped_column(String(255), nullable=True)

    db_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    db_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    db_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    db_user: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ssl_mode: Mapped[str | None] = mapped_column(String(30), nullable=True)
    provisioning_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    db_status: Mapped[str | None] = mapped_column(String(20), nullable=True, default=TenantDBStatus.NOT_PROVISIONED.value)
    db_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    db_last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provisioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    base_currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD")
    timezone: Mapped[str] = mapped_column(Text, nullable=False, default="America/Toronto")
    country_code: Mapped[str | None] = mapped_column(CHAR(2), nullable=True)
    billing_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    billing_provider: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    # tenant: JWT sub = tenant_users.id; platform: legacy platform_users.id (UUID). Per-tenant cutover only.
    tenant_auth_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="platform", server_default="platform")
    #: When true (default), a global booking-broker match may auto-create a tenant `brokers` row. Opt out for suggest-only.
    broker_auto_create_from_global: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    #: People-level onboarding UI: combined (single surface) vs segmented (downstream HR/payroll/ops). Not driver-only.
    person_setup_ui_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="combined", default="combined"
    )
    #: How many days a document-request applicant link stays valid. Default 21.
    doc_request_link_expiry_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="21", default=21
    )
    #: Days a sent offer (compensation agreement) stays valid. Default 14; applies to newly sent offers only.
    offer_validity_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="14", default=14)
    # people.user_id (24-char external id) of the owner's People record in this company's database.
    owner_person_user_id: Mapped[str | None] = mapped_column(CHAR(24), nullable=True)
    owner_profile_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("platform_owner_profiles.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    owner_profile = relationship("PlatformOwnerProfile", backref="tenants")
    subscriptions = relationship("PlatformSubscription", back_populates="tenant", cascade="all, delete-orphan")
    onboarding_payload = relationship(
        "PlatformOnboardingPayload", back_populates="tenant", cascade="all, delete-orphan", uselist=False
    )


class OnboardingStatus(str, Enum):
    PENDING = "PENDING"
    STALE = "STALE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class PlatformOnboardingPayload(Base):
    """Server-side signup payload; prefill at setup, consumed on complete. Expires (e.g. 7 days)."""

    __tablename__ = "platform_onboarding_payloads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=True, unique=True, index=True)
    normalized_email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    normalized_slug: Mapped[str | None] = mapped_column(String(63), nullable=True, index=True)
    payload_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=OnboardingStatus.PENDING.value, server_default="PENDING")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tenant = relationship("PlatformTenant", back_populates="onboarding_payload")
    otp_tokens: Mapped[list["PlatformOTPToken"]] = relationship("PlatformOTPToken", back_populates="onboarding_payload", cascade="all, delete-orphan")


class PlatformUser(Base):
    __tablename__ = "platform_users"
    __table_args__ = (UniqueConstraint("email", name="uq_platform_users_email"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    verification_token_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verification_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    password_reset_token_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_reset_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="dark", server_default="dark")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    otp_tokens = relationship("PlatformOTPToken", back_populates="user", cascade="all, delete-orphan")


class PlatformSubscription(Base):
    __tablename__ = "platform_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False)
    plan: Mapped[str] = mapped_column(String(50), nullable=False, default=SubscriptionPlan.TRIAL.value)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=SubscriptionStatus.TRIAL_ACTIVE.value)
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # pf04 (2026-12-15): package chosen at signup (intent only) and when the trial really started (provisioning succeeded)
    package_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    trial_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # pf05: catalogue version in force when the trial started (terms snapshot); plain id, versions are never deleted once published
    catalogue_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # pf07 (manual billing): full access is guaranteed through this date (before the grace period); set by the invoice/payment flow
    access_through: Mapped[date | None] = mapped_column(Date, nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # pf08: access ends on this date, then the daily job marks the subscription CANCELLED
    cancel_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    tenant = relationship("PlatformTenant", back_populates="subscriptions")


class PlatformLoginOtpChallenge(Base):
    """
    One server-side login step-up attempt: password verified for tenant+email, OTP pending, then single session issuance.
    """

    __tablename__ = "platform_login_otp_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    email_norm: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    password_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    otp_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformOTPToken(Base):
    __tablename__ = "platform_otp_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    purpose: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=True, index=True
    )
    login_challenge_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("platform_login_otp_challenges.id", ondelete="CASCADE"), nullable=True, index=True
    )
    user_id: Mapped[str | None] = mapped_column(ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=True)
    onboarding_payload_id: Mapped[int | None] = mapped_column(
        ForeignKey("platform_onboarding_payloads.id", ondelete="SET NULL"), nullable=True, index=True
    )
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    request_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("PlatformUser", back_populates="otp_tokens")
    onboarding_payload: Mapped["PlatformOnboardingPayload | None"] = relationship(
        "PlatformOnboardingPayload", back_populates="otp_tokens", foreign_keys=[onboarding_payload_id]
    )


class PlatformSecurityEvent(Base):
    __tablename__ = "platform_security_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    tenant_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)


class OnboardingTokenLookup(Base):
    """
    Platform-only: resolve onboarding invite token -> (tenant_id, application_id).
    Used so applicant routes can resolve tenant from token, not from host.
    All application data stays in tenant DB.
    """
    __tablename__ = "onboarding_token_lookup"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    application_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformLoginUnlockStepUpPending(Base):
    """
    Platform-only: after an operator clears sign-in friction for a workspace+identity, the next successful
    password verification must complete login step-up (OTP) once. Row deleted when step-up completes session issuance.
    Does not replace password-fail streak rules; complements unlock that clears streak state.
    """

    __tablename__ = "platform_login_unlock_step_up_pending"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email_fingerprint", name="uq_plusup_tenant_fp"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_fingerprint: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformLoginPasswordFailStreak(Base):
    """
    Platform-only: sliding-window count of consecutive failed password verifications per tenant + email fingerprint.
    Used to require human verification (Turnstile) before the next password check when armed.
    """

    __tablename__ = "platform_login_password_fail_streaks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email_fingerprint", name="uq_plpfs_tenant_fp"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_fingerprint: Mapped[str] = mapped_column(String(32), nullable=False)
    streak_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformLoginFailureEvent(Base):
    """Platform-only audit of tenant login failures (operator diagnostics; not for tenant DB)."""

    __tablename__ = "platform_login_failure_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_slug: Mapped[str] = mapped_column(String(63), nullable=False)
    tenant_auth_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email_fingerprint: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_host: Mapped[str | None] = mapped_column(String(255), nullable=True)


class PlatformWorkspaceIntakeRequest(Base):
    """Minimal public intake before full signup; platform DB only (no tenant access)."""

    __tablename__ = "platform_workspace_intake_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False)
    selected_package_code: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    intake_token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    continuation_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    continuation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformGmailMailboxIndex(Base):
    """Maps normalized Gmail address to platform tenant for Pub/Sub ingestion webhooks (no tenant Host header)."""

    __tablename__ = "platform_gmail_mailbox_index"
    __table_args__ = (UniqueConstraint("gmail_address_norm", name="uq_platform_gmail_mailbox_index_norm"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    gmail_address_norm: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class PlatformTaxFormTemplate(Base):
    """Official blank government tax form (TD1 etc.), maintained centrally by the platform administrator.

    Published rows are never overwritten or deleted (database trigger); a revised form is a new row. Tenant tax-claim
    rows record code, revision, year, jurisdiction and sha256 instead of referencing this table across databases."""

    __tablename__ = "platform_tax_form_templates"
    __table_args__ = (
        UniqueConstraint("country_code", "jurisdiction", "tax_year", "form_code", "revision", name="uq_platform_tax_form_templates_revision"),
        UniqueConstraint("sha256", name="uq_platform_tax_form_templates_sha256"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(3), nullable=False)
    tax_year: Mapped[int] = mapped_column(Integer, nullable=False)
    form_code: Mapped[str] = mapped_column(String(20), nullable=False)
    revision: Mapped[str] = mapped_column(String(40), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    field_map: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    source_reference: Mapped[str | None] = mapped_column(Text)
    published_by_platform_admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("platform_admins.id", ondelete="RESTRICT"), nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")


class SignupAttemptRevocation(Base):
    """A cancelled signup attempt (owner approval 2026-12-14). Only a SHA-256 of the random attempt id is kept, until the longest link of
    that attempt would have expired. See alembic_platform/versions/pf03_signup_attempt_revocations.py."""

    __tablename__ = "signup_attempt_revocations"

    attempt_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CatalogueVersion(Base):
    """Platform price catalogue version (owner 2026-12-15: prices and trial length set on Platform, never in code). See pf05."""

    __tablename__ = "platform_catalogue_versions"
    __table_args__ = (
        UniqueConstraint("version_no", name="uq_platform_catalogue_versions_version_no"),
        CheckConstraint("status in ('DRAFT','PUBLISHED','RETIRED')", name="ck_platform_catalogue_versions_status"),
        CheckConstraint("trial_days between 1 and 90", name="ck_platform_catalogue_versions_trial_days"),
        Index("uq_platform_catalogue_versions_one_published", "status", unique=True, postgresql_where=text("status = 'PUBLISHED'")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="CAD")
    trial_days: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    published_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    publish_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CataloguePrice(Base):
    __tablename__ = "platform_catalogue_prices"
    __table_args__ = (
        UniqueConstraint("version_id", "package_code", name="uq_platform_catalogue_prices_version_package"),
        CheckConstraint("coalesce(monthly_cents,0) >= 0 and coalesce(annual_cents,0) >= 0 and coalesce(extra_unit_cents,0) >= 0 "
                        "and coalesce(extra_seat_cents,0) >= 0 and included_units >= 0 and included_seats >= 0",
                        name="ck_platform_catalogue_prices_not_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version_id: Mapped[int] = mapped_column(Integer, ForeignKey("platform_catalogue_versions.id", ondelete="RESTRICT"), nullable=False)
    package_code: Mapped[str] = mapped_column(String(30), nullable=False)
    offered: Mapped[bool] = mapped_column(Boolean, nullable=False)
    monthly_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    annual_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    included_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    included_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_unit_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_seat_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SubscriptionGrant(Base):
    """Dated, reasoned, revocable grant on a company id (MASTER C4: internal Demo = explicit audited non-billable grant, no slug bypass)."""

    __tablename__ = "platform_subscription_grants"
    __table_args__ = (CheckConstraint("kind in ('INTERNAL_NON_BILLABLE')", name="ck_platform_subscription_grants_kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    review_by: Mapped[date] = mapped_column(Date, nullable=False)
    granted_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class BillingAuditEvent(Base):
    """Append-only audit of catalogue and grant actions."""

    __tablename__ = "platform_billing_audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(40), nullable=False)
    subject_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    tenant_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class SubscriptionTerms(Base):
    """Agreed terms for one company (pf07). Append-only: the newest row is the current agreement."""
    __tablename__ = "platform_subscription_terms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False)
    package_code: Mapped[str] = mapped_column(String(30), nullable=False)
    billing_interval: Mapped[str] = mapped_column(String(10), nullable=False)
    base_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    price_source: Mapped[str] = mapped_column(String(10), nullable=False)
    units: Mapped[int] = mapped_column(Integer, nullable=False)
    seats: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    discount_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tax_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    catalogue_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tax_label: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Invoice(Base):
    __tablename__ = "platform_invoices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_no: Mapped[str] = mapped_column(String(30), nullable=False)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False)
    terms_id: Mapped[int] = mapped_column(Integer, ForeignKey("platform_subscription_terms.id", ondelete="RESTRICT"), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    lines: Mapped[str] = mapped_column(Text, nullable=False)
    subtotal_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    tax_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    issued_by: Mapped[str] = mapped_column(String(255), nullable=False)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    voided_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    void_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_label: Mapped[str | None] = mapped_column(String(40), nullable=True)


class Payment(Base):
    __tablename__ = "platform_payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    payer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reverses_payment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("platform_payments.id", ondelete="RESTRICT"), nullable=True)
    reverse_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)


class PaymentAllocation(Base):
    __tablename__ = "platform_payment_allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(Integer, ForeignKey("platform_payments.id", ondelete="RESTRICT"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(Integer, ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BillingSeller(Base):
    """Single row (id = 1): who is selling and how customers pay. Printed on every invoice."""
    __tablename__ = "platform_billing_seller"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    legal_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    payment_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    invoice_footer: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CreditNote(Base):
    __tablename__ = "platform_credit_notes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    credit_no: Mapped[str] = mapped_column(String(30), nullable=False)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(Integer, ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BillingNotice(Base):
    """One customer email attempt. dedupe_key is unique, so a reminder is never sent twice."""
    __tablename__ = "platform_billing_notices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False)
    invoice_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(120), nullable=False)
    sent_to: Mapped[str] = mapped_column(String(254), nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BillingSettings(Base):
    """Single row (id = 1). Automation starts OFF."""
    __tablename__ = "platform_billing_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    auto_invoice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    invoice_lead_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    default_due_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    emails_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
