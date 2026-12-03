"""Tenant-scoped email connection config. V1: one primary Gmail per tenant.

Tokens stored encrypted in tenant DB. Uses app.utils.encryption (Fernet).
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as _sa
from sqlalchemy import Boolean, DateTime, Integer, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TenantEmailAccount(Base):
    """One row per tenant/provider. Gmail only for V1; one primary per tenant."""

    __tablename__ = "tenant_email_accounts"
    __table_args__ = (
        _sa.Index("ix_tenant_email_accounts_tenant_provider_primary", "tenant_id", "provider", "is_primary"),
        _sa.UniqueConstraint("tenant_id", "provider", name="uq_tenant_email_accounts_tenant_provider_primary"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    email_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default="CONNECTED")
    access_token_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    refresh_token_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    token_expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scope: Mapped[str | None] = mapped_column(String(512), nullable=True)
    provider_account_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gmail_history_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gmail_watch_expiration_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_gmail_webhook_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ms_graph_subscription_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ms_graph_subscription_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ms_graph_subscription_expiration_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ms_graph_delta_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    ms_graph_last_notification_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ms_graph_last_delta_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ms_graph_last_sync_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ms_graph_last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    connected_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
