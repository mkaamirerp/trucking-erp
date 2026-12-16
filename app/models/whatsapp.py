"""WhatsApp test transport (docs/messaging/MASTER.md). No secrets here: only the name and version of the stored credential."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class WhatsAppAccount(Base):
    __tablename__ = "whatsapp_accounts"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_whatsapp_accounts_tenant"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    phone_number_id: Mapped[str] = mapped_column(String(32), nullable=False)
    waba_id: Mapped[str] = mapped_column(String(32), nullable=False)
    test_recipient: Mapped[str] = mapped_column(String(20), nullable=False)  # digits only; the ONE number this test may message
    api_version: Mapped[str] = mapped_column(String(8), nullable=False)
    secret_name: Mapped[str] = mapped_column(String(255), nullable=False)
    secret_version: Mapped[int] = mapped_column(Integer, nullable=False)
    webhook_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by_user_id: Mapped[int | None] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider_message_id", name="uq_whatsapp_messages_provider_id"),
        CheckConstraint("direction IN ('out','in')", name="ck_whatsapp_messages_direction"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(3), nullable=False)
    peer_number: Mapped[str] = mapped_column(String(20), nullable=False)
    message_type: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    provider_message_id: Mapped[str | None] = mapped_column(String(255))  # null only when Meta refused the send
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    error: Mapped[str | None] = mapped_column(String(255))
    sent_by_user_id: Mapped[int | None] = mapped_column(BigInteger)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
