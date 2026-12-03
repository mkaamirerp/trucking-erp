from __future__ import annotations

import sqlalchemy as _sa
from sqlalchemy import String, Date, Boolean, DateTime, Text, ForeignKey, Integer, BigInteger, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

REVIEW_STATUS_REQUESTED = "REQUESTED"
REVIEW_STATUS_UPLOADED = "UPLOADED"
REVIEW_STATUS_ACCEPTED = "ACCEPTED"
REVIEW_STATUS_REJECTED = "REJECTED"


class PeopleDocument(Base):
    __tablename__ = "people_documents"
    __table_args__ = (
        _sa.Index("ix_driver_documents_doc_type", "doc_type"),
        _sa.Index("ix_driver_documents_expiry_date", "expiry_date"),
        _sa.Index("ix_driver_documents_is_active", "is_active"),
        _sa.Index("ix_driver_documents_is_current", "is_current"),
        _sa.Index("ix_driver_documents_tenant_id", "tenant_id"),
        _sa.Index("ix_people_documents_tenant_id_person_id", "tenant_id", "person_id"),
        _sa.ForeignKeyConstraint(["source_application_id"], ["person_applications.id"], name="fk_people_documents_source_application", ondelete="SET NULL"),
        _sa.ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"], name="fk_people_documents_tenant_person_to_people", ondelete="RESTRICT"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)

    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)

    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    doc_subtype: Mapped[str | None] = mapped_column(String(50), nullable=True)
    issuing_country_snapshot: Mapped[str | None] = mapped_column(String(10), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    document_date: Mapped[Date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Date | None] = mapped_column(Date, nullable=True)

    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE", server_default=_sa.text("'ACTIVE'::character varying"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=_sa.text("true"))

    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default=REVIEW_STATUS_UPLOADED)
    reviewed_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_application_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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
