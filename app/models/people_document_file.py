from __future__ import annotations

from datetime import datetime

import sqlalchemy as _sa
from sqlalchemy import String, Boolean, DateTime, BigInteger, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class PeopleDocumentFile(Base):
    __tablename__ = "people_document_files"
    __table_args__ = (
        _sa.Index("ix_driver_document_files_driver_document_id", "people_document_id"),
        _sa.Index("ix_driver_document_files_is_active", "is_active"),
        _sa.Index("ix_driver_document_files_tenant_id", "tenant_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)

    people_document_id: Mapped[int] = mapped_column(ForeignKey("people_documents.id", ondelete="CASCADE"), nullable=False)

    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)

    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=_sa.text("true"))
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    document = relationship("PeopleDocument", back_populates="files")
