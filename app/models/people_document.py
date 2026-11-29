from __future__ import annotations

from sqlalchemy import String, Date, Boolean, DateTime, Text, ForeignKey, Integer, BigInteger, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

REVIEW_STATUS_REQUESTED = "REQUESTED"
REVIEW_STATUS_UPLOADED = "UPLOADED"
REVIEW_STATUS_ACCEPTED = "ACCEPTED"
REVIEW_STATUS_REJECTED = "REJECTED"


class PeopleDocument(Base):
    __tablename__ = "people_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)

    doc_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    doc_subtype: Mapped[str | None] = mapped_column(String(50), nullable=True)
    issuing_country_snapshot: Mapped[str | None] = mapped_column(String(10), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    document_date: Mapped[Date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Date | None] = mapped_column(Date, nullable=True, index=True)

    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    review_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=REVIEW_STATUS_UPLOADED, server_default=text("'UPLOADED'")
    )
    reviewed_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_application_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        index=True,
    )
    deactivated_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    files = relationship(
        "PeopleDocumentFile",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
