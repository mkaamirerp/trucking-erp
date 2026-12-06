"""People-first models: Person, PersonRole.

Onboarding intake/review is modeled here. The operational dispatch roster row is `Driver` in
`app.models.driver`, materialized on canonical DRIVER application approval (see application_onboarding router).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

import sqlalchemy as _sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.person_work_details import PersonWorkDetails

# Canonical workforce lifecycle (Slice 1). Login LOCKED is a separate account concern.
PEOPLE_STATUS_ACTIVE = "ACTIVE"
PEOPLE_STATUS_SUSPENDED = "SUSPENDED"
PEOPLE_STATUS_DISABLED = "DISABLED"
PEOPLE_STATUSES = frozenset(
    {PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_SUSPENDED, PEOPLE_STATUS_DISABLED}
)


class Person(Base):
    __tablename__ = "people"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_people_tenant_id_id"),
        CheckConstraint("employee_id_series IN ('E', 'O')", name="ck_people_employee_id_series"),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DISABLED')",
            name="ck_people_status_lifecycle",
        ),
        Index("ix_people_tenant_id", "tenant_id"),
        
        Index("ix_people_tenant_status", "tenant_id", "status"),
        _sa.Index("uq_people_tenant_email_norm", "tenant_id", _sa.text("lower(btrim(email::text))"), unique=True, postgresql_where=_sa.text("(COALESCE(btrim((email)::text), ''::text) <> ''::text)")),
        _sa.Index("uq_people_tenant_employee_number", "tenant_id", "employee_number", unique=True, postgresql_where=_sa.text("(employee_number IS NOT NULL)")),
        _sa.Index("uq_people_tenant_platform_user_id", "tenant_id", "platform_user_id", unique=True, postgresql_where=_sa.text("(platform_user_id IS NOT NULL)")),
        _sa.Index("uq_people_tenant_user_id", "tenant_id", "user_id", unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(24), nullable=False, server_default=_sa.text("\"left\"(replace((gen_random_uuid())::text, '-'::text, ''::text), 24)"))
    employee_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # "E" employee, "O" owner-operator or Driver Inc./LLC; fixed when the number is issued (one running number).
    employee_id_series: Mapped[str | None] = mapped_column(String(1), nullable=True)

    @property
    def employee_id(self) -> str | None:
        """The ID as people see it, e.g. E305 or O306."""
        if self.employee_number is None:
            return None
        return f"{self.employee_id_series or ''}{self.employee_number}"
    platform_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default=PEOPLE_STATUS_ACTIVE,
        default=PEOPLE_STATUS_ACTIVE,
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    sex: Mapped[str | None] = mapped_column(String(20), nullable=True)
    height: Mapped[str | None] = mapped_column(String(20), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    mobile_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    home_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    work_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    zip_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country: Mapped[str | None] = mapped_column(String(10), nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    emergency_contact_relationship: Mapped[str | None] = mapped_column(String(50), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tax_id_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    tax_id_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    tax_id_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    tax_id_country: Mapped[str | None] = mapped_column(String(10), nullable=True)
    nationality: Mapped[str | None] = mapped_column(String(100), nullable=True)
    years_experience: Mapped[str | None] = mapped_column(String(50), nullable=True)
    total_miles: Mapped[str | None] = mapped_column(String(50), nullable=True)
    equipment_types: Mapped[str | None] = mapped_column(Text, nullable=True)
    accidents_last_3_years: Mapped[str | None] = mapped_column(String(50), nullable=True)
    violations_last_3_years: Mapped[str | None] = mapped_column(String(50), nullable=True)
    employment_relationship_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    driver_operating_subtype: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_team_driver: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    team_role_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    provides_own_truck: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    provides_own_trailer: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    equipment_contribution_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    insurance_commercial_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    hire_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    termination_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    agree_info_accurate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    agree_background_check: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    agree_dot_compliance: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    application_compliance_acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    employment_history: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    personal_references: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    roles: Mapped[list["PersonRole"]] = relationship(
        "PersonRole",
        back_populates="person",
        cascade="all, delete-orphan",
    )
    person_work_details: Mapped["PersonWorkDetails | None"] = relationship(
        "PersonWorkDetails",
        back_populates="person",
        uselist=False,
        cascade="all, delete-orphan",
    )

class PersonRole(Base):
    __tablename__ = "person_roles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_person_roles_tenant_person_to_people",
            ondelete="CASCADE",
        ),
        Index("ix_person_roles_tenant_id", "tenant_id"),
        Index("ix_person_roles_person_id", "person_id"),
        _sa.UniqueConstraint("tenant_id", "person_id", "role_code", name="uq_person_roles_tenant_person_role"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    role_code: Mapped[str] = mapped_column(Text, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    person: Mapped["Person"] = relationship("Person", back_populates="roles")
