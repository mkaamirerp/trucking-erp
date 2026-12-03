from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as _sa
from sqlalchemy import BigInteger, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PeopleDocumentUploadToken(Base):
    """Tokenized upload links for People documents (post-hire; not onboarding)."""

    __tablename__ = "people_document_upload_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_people_document_upload_tokens_person",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("token_hash", name="uq_people_document_upload_tokens_token_hash"),
        _sa.Index("ix_people_document_upload_tokens_tenant_person", "tenant_id", "person_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    document_ids: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
