"""Company email: many mailboxes per company, module mapping, and who may use which mailbox (owner 2026-12-12).

A mailbox belongs to the company, not to an employee. The SMTP password is NOT in these tables: it is encrypted in the
platform secret store (``credential_ref``) and never returned by the API.

* ``tenant_company_mailboxes``: one row per mailbox. It may send only when it is active AND its last passed test was on
  the exact settings now saved (``verified_version == config_version``). ``config_version`` goes up on every
  delivery-relevant change (sender email, server, port, username, encryption, password).
* ``tenant_company_email_mappings``: which mailbox serves which business purpose (module). Many purposes may share one
  mailbox. No purpose is mapped by default; an unmapped purpose is a clear configuration error, never a fallback.
* ``tenant_company_mailbox_access``: which people may send through which mailbox. Revoking keeps the row (history).
"""
from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKeyConstraint, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

STATUS_NOT_TESTED = "NOT_TESTED"
STATUS_READY = "READY"
STATUS_FAILED = "FAILED"
ENCRYPTIONS = ("starttls", "ssl")

# Business purposes (modules) a mailbox can be mapped to. Codes are fixed; mailbox addresses never are.
PURPOSES: dict[str, str] = {
    "general": "General communication",
    "onboarding": "Onboarding",
    "hr": "HR",
    "dispatch": "Dispatch",
    "payroll": "Payroll",
    "accounting": "Accounting",
    "management": "Management",
}
_PURPOSE_SQL = ", ".join(f"'{code}'" for code in PURPOSES)


class TenantCompanyMailbox(Base):
    __tablename__ = "tenant_company_mailboxes"
    __table_args__ = (
        sa.UniqueConstraint("id", "tenant_id", name="uq_tenant_company_mailboxes_id_tenant"),
        sa.Index("uq_tenant_company_mailboxes_tenant_email", "tenant_id", text("lower(sender_email)"), unique=True),
        sa.CheckConstraint("status IN ('NOT_TESTED', 'READY', 'FAILED')", name="ck_tenant_company_mailboxes_status"),
        sa.CheckConstraint("encryption IN ('starttls', 'ssl')", name="ck_tenant_company_mailboxes_encryption"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    smtp_host: Mapped[str] = mapped_column(String(255), nullable=False)
    smtp_port: Mapped[int] = mapped_column(Integer, nullable=False)
    smtp_username: Mapped[str] = mapped_column(String(255), nullable=False)
    encryption: Mapped[str] = mapped_column(String(10), nullable=False, server_default="starttls")
    credential_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    config_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    verified_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="NOT_TESTED")
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_recipient: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_test_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    @property
    def verified(self) -> bool:
        return self.verified_version is not None and self.verified_version == self.config_version

    @property
    def usable(self) -> bool:
        return bool(self.is_active and self.verified and self.credential_ref)


class TenantCompanyEmailMapping(Base):
    __tablename__ = "tenant_company_email_mappings"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "purpose", name="uq_tenant_company_email_mappings_purpose"),
        ForeignKeyConstraint(["mailbox_id", "tenant_id"], ["tenant_company_mailboxes.id", "tenant_company_mailboxes.tenant_id"],
                             name="fk_tenant_company_email_mappings_mailbox", ondelete="RESTRICT"),
        sa.CheckConstraint(f"purpose IN ({_PURPOSE_SQL})", name="ck_tenant_company_email_mappings_purpose"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)
    mailbox_id: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class TenantCompanyMailboxAccess(Base):
    __tablename__ = "tenant_company_mailbox_access"
    __table_args__ = (
        ForeignKeyConstraint(["mailbox_id", "tenant_id"], ["tenant_company_mailboxes.id", "tenant_company_mailboxes.tenant_id"],
                             name="fk_tenant_company_mailbox_access_mailbox", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                             name="fk_tenant_company_mailbox_access_person", ondelete="RESTRICT"),
        sa.Index("uq_tenant_company_mailbox_access_active", "mailbox_id", "person_id", unique=True,
                 postgresql_where=text("revoked_at IS NULL")),
        sa.Index("ix_tenant_company_mailbox_access_person", "tenant_id", "person_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    mailbox_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    granted_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
