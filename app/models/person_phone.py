import sqlalchemy as _sa
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKeyConstraint, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class PersonPhone(Base):
    __tablename__ = "person_phones"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_person_phones_tenant_person_to_people",
            ondelete="CASCADE",
        ),
        Index("ix_person_phones_tenant_id", "tenant_id"),
        Index("ix_person_phones_person_id", "person_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )

    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)

    label: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    extension: Mapped[str | None] = mapped_column(String(10), nullable=True)

    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default=_sa.text("false"))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default=_sa.text("false"))

    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, server_default=_sa.text("true"))
    deactivated_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

