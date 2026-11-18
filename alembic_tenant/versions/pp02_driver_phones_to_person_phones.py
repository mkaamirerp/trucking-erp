"""People: driver_phones -> person_phones keyed by person_id (rename sheet row 2, owner decision B).

Revision ID: pp02_person_phones
Revises: pp03_rename_person_work_details

Creates person_phones (person_id + tenant-scoped composite FK to people), copies every driver_phones row by mapping
drivers.id -> drivers.person_id (same ids kept), then drops driver_phones. A row whose driver has no person stops the
migration (nothing is lost silently). Idempotent. Downgrade recreates driver_phones empty-keyed by drivers (rows whose
person has no driver are not restorable and stop the downgrade).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp02_person_phones"
down_revision = "pp03_rename_person_work_details"
branch_labels = None
depends_on = None


def _columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(50), nullable=True),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("extension", sa.String(10), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deactivated_reason", sa.String(255), nullable=True),
    ]


_COPY = "id, tenant_id, label, phone, extension, is_primary, is_verified, notes, created_at, updated_at, is_active, deactivated_at, deactivated_reason"


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("person_phones"):
        op.create_table(
            "person_phones",
            *_columns(),
            sa.Column("person_id", sa.BigInteger(), nullable=False),
            sa.ForeignKeyConstraint(
                ["tenant_id", "person_id"],
                ["people.tenant_id", "people.id"],
                name="fk_person_phones_tenant_person_to_people",
                ondelete="CASCADE",
            ),
        )
        op.create_index("ix_person_phones_tenant_id", "person_phones", ["tenant_id"])
        op.create_index("ix_person_phones_person_id", "person_phones", ["person_id"])
    if not insp.has_table("driver_phones"):
        return
    total = bind.execute(sa.text("SELECT count(*) FROM driver_phones")).scalar()
    unmapped = bind.execute(
        sa.text(
            "SELECT count(*) FROM driver_phones p LEFT JOIN drivers d ON d.id = p.driver_id "
            "WHERE d.person_id IS NULL"
        )
    ).scalar()
    if unmapped:
        raise RuntimeError(f"{unmapped} driver_phones row(s) belong to a driver without a person; fix them first.")
    if total:
        bind.execute(
            sa.text(
                f"INSERT INTO person_phones ({_COPY}, person_id) "
                f"SELECT p.id, p.tenant_id, p.label, p.phone, p.extension, p.is_primary, p.is_verified, p.notes, "
                f"p.created_at, p.updated_at, p.is_active, p.deactivated_at, p.deactivated_reason, d.person_id "
                f"FROM driver_phones p JOIN drivers d ON d.id = p.driver_id "
                f"ON CONFLICT (id) DO NOTHING"
            )
        )
        bind.execute(
            sa.text("SELECT setval(pg_get_serial_sequence('person_phones','id'), (SELECT max(id) FROM person_phones))")
        )
    op.drop_table("driver_phones")


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("driver_phones"):
        op.create_table(
            "driver_phones",
            *_columns(),
            sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False),
        )
        op.create_index("ix_driver_phones_tenant_id", "driver_phones", ["tenant_id"])
        op.create_index("ix_driver_phones_driver_id", "driver_phones", ["driver_id"])
    if not insp.has_table("person_phones"):
        return
    unmapped = bind.execute(
        sa.text(
            "SELECT count(*) FROM person_phones p LEFT JOIN drivers d ON d.person_id = p.person_id "
            "AND d.tenant_id = p.tenant_id WHERE d.id IS NULL"
        )
    ).scalar()
    if unmapped:
        raise RuntimeError(f"{unmapped} person_phones row(s) have no driver row; cannot downgrade.")
    bind.execute(
        sa.text(
            f"INSERT INTO driver_phones ({_COPY}, driver_id) "
            f"SELECT p.id, p.tenant_id, p.label, p.phone, p.extension, p.is_primary, p.is_verified, p.notes, "
            f"p.created_at, p.updated_at, p.is_active, p.deactivated_at, p.deactivated_reason, "
            f"(SELECT min(d.id) FROM drivers d WHERE d.person_id = p.person_id AND d.tenant_id = p.tenant_id) "
            f"FROM person_phones p ON CONFLICT (id) DO NOTHING"
        )
    )
    op.drop_table("person_phones")
