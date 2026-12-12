"""A company's own outgoing mailbox (owner 2026-12-12). One row per company (tenant), in the company's own database.

Compensation notices, employment offers and other company business mail go out from this mailbox, never from the
platform's system sender (OTP, password reset, security notices). The SMTP password is NOT here: it is encrypted in the
platform secret store (``credential_ref``) and never returned by the API. The mailbox may send only after a test passed
on the exact settings now saved (``status`` = READY); any change to the settings or password puts it back to NOT_TESTED.
"""
from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

STATUS_NOT_TESTED = "NOT_TESTED"
STATUS_READY = "READY"
STATUS_FAILED = "FAILED"
ENCRYPTIONS = ("starttls", "ssl", "none")


class TenantCompanyEmail(Base):
    __tablename__ = "tenant_company_email_settings"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", name="uq_tenant_company_email_settings_tenant"),
        sa.CheckConstraint("status IN ('NOT_TESTED', 'READY', 'FAILED')", name="ck_tenant_company_email_status"),
        sa.CheckConstraint("encryption IN ('starttls', 'ssl', 'none')", name="ck_tenant_company_email_encryption"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(255), nullable=False)
    smtp_host: Mapped[str] = mapped_column(String(255), nullable=False)
    smtp_port: Mapped[int] = mapped_column(Integer, nullable=False)
    smtp_username: Mapped[str] = mapped_column(String(255), nullable=False)
    encryption: Mapped[str] = mapped_column(String(10), nullable=False, server_default="starttls")
    credential_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="NOT_TESTED")
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_recipient: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_test_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
