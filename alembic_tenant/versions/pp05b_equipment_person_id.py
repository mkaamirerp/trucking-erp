"""Row 5 module 2: equipment tables driver_id -> person_id (rename sheet row 5, owner-approved).

Revision ID: pp05b_equipment_person_id
Revises: pp05a_trips_loads_person_id

driver_equipment_defaults (PK tenant_id, driver_id) and equipment_current_attachments (nullable driver_id with a
unique partial index) now reference people through person_id (tenant-scoped composite FK, RESTRICT). Rows are copied
via drivers.person_id; a row whose driver has no person stops the migration. Downgrade restores driver_id from the
person's operational drivers row (lowest id) and stops if a person has none.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp05b_equipment_person_id"
down_revision = "pp05a_trips_loads_person_id"
branch_labels = None
depends_on = None


def _has(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return insp.has_table(table) and column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if _has("driver_equipment_defaults", "driver_id"):
        missing = bind.execute(
            sa.text(
                "SELECT count(*) FROM driver_equipment_defaults e LEFT JOIN drivers d "
                "ON d.tenant_id = e.tenant_id AND d.id = e.driver_id WHERE d.person_id IS NULL"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} driver_equipment_defaults row(s) belong to a driver without a person.")
        op.add_column("driver_equipment_defaults", sa.Column("person_id", sa.BigInteger(), nullable=True))
        bind.execute(
            sa.text(
                "UPDATE driver_equipment_defaults e SET person_id = d.person_id FROM drivers d "
                "WHERE d.tenant_id = e.tenant_id AND d.id = e.driver_id"
            )
        )
        op.drop_constraint("fk_equipment_defaults_driver_tenant", "driver_equipment_defaults", type_="foreignkey")
        op.drop_constraint("pk_driver_equipment_defaults", "driver_equipment_defaults", type_="primary")
        op.drop_column("driver_equipment_defaults", "driver_id")
        op.alter_column("driver_equipment_defaults", "person_id", nullable=False)
        op.create_primary_key("pk_driver_equipment_defaults", "driver_equipment_defaults", ["tenant_id", "person_id"])
        op.create_foreign_key(
            "fk_equipment_defaults_person_tenant", "driver_equipment_defaults", "people",
            ["tenant_id", "person_id"], ["tenant_id", "id"], ondelete="RESTRICT",
        )
    if _has("equipment_current_attachments", "driver_id"):
        missing = bind.execute(
            sa.text(
                "SELECT count(*) FROM equipment_current_attachments e LEFT JOIN drivers d "
                "ON d.tenant_id = e.tenant_id AND d.id = e.driver_id "
                "WHERE e.driver_id IS NOT NULL AND d.person_id IS NULL"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} equipment_current_attachments row(s) belong to a driver without a person.")
        op.add_column("equipment_current_attachments", sa.Column("person_id", sa.BigInteger(), nullable=True))
        bind.execute(
            sa.text(
                "UPDATE equipment_current_attachments e SET person_id = d.person_id FROM drivers d "
                "WHERE d.tenant_id = e.tenant_id AND d.id = e.driver_id"
            )
        )
        op.execute(sa.text("DROP INDEX IF EXISTS uq_equipment_current_tenant_driver"))
        op.drop_constraint("fk_equipment_attachments_driver_tenant", "equipment_current_attachments", type_="foreignkey")
        op.drop_column("equipment_current_attachments", "driver_id")
        op.create_foreign_key(
            "fk_equipment_attachments_person_tenant", "equipment_current_attachments", "people",
            ["tenant_id", "person_id"], ["tenant_id", "id"], ondelete="RESTRICT",
        )
        op.execute(
            sa.text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_equipment_current_tenant_person "
                "ON equipment_current_attachments (tenant_id, person_id) WHERE person_id IS NOT NULL"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _has("driver_equipment_defaults", "person_id"):
        missing = bind.execute(
            sa.text(
                "SELECT count(*) FROM driver_equipment_defaults e WHERE NOT EXISTS (SELECT 1 FROM drivers d "
                "WHERE d.tenant_id = e.tenant_id AND d.person_id = e.person_id)"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} driver_equipment_defaults row(s) have a person without a drivers row.")
        op.add_column("driver_equipment_defaults", sa.Column("driver_id", sa.Integer(), nullable=True))
        bind.execute(
            sa.text(
                "UPDATE driver_equipment_defaults e SET driver_id = (SELECT min(d.id) FROM drivers d "
                "WHERE d.tenant_id = e.tenant_id AND d.person_id = e.person_id)"
            )
        )
        op.drop_constraint("fk_equipment_defaults_person_tenant", "driver_equipment_defaults", type_="foreignkey")
        op.drop_constraint("pk_driver_equipment_defaults", "driver_equipment_defaults", type_="primary")
        op.drop_column("driver_equipment_defaults", "person_id")
        op.alter_column("driver_equipment_defaults", "driver_id", nullable=False)
        op.create_primary_key("pk_driver_equipment_defaults", "driver_equipment_defaults", ["tenant_id", "driver_id"])
        op.create_foreign_key(
            "fk_equipment_defaults_driver_tenant", "driver_equipment_defaults", "drivers",
            ["tenant_id", "driver_id"], ["tenant_id", "id"], ondelete="RESTRICT",
        )
    if _has("equipment_current_attachments", "person_id"):
        missing = bind.execute(
            sa.text(
                "SELECT count(*) FROM equipment_current_attachments e WHERE e.person_id IS NOT NULL AND NOT EXISTS "
                "(SELECT 1 FROM drivers d WHERE d.tenant_id = e.tenant_id AND d.person_id = e.person_id)"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} equipment_current_attachments row(s) have a person without a drivers row.")
        op.add_column("equipment_current_attachments", sa.Column("driver_id", sa.Integer(), nullable=True))
        bind.execute(
            sa.text(
                "UPDATE equipment_current_attachments e SET driver_id = (SELECT min(d.id) FROM drivers d "
                "WHERE d.tenant_id = e.tenant_id AND d.person_id = e.person_id) WHERE e.person_id IS NOT NULL"
            )
        )
        op.execute(sa.text("DROP INDEX IF EXISTS uq_equipment_current_tenant_person"))
        op.drop_constraint("fk_equipment_attachments_person_tenant", "equipment_current_attachments", type_="foreignkey")
        op.drop_column("equipment_current_attachments", "person_id")
        op.create_foreign_key(
            "fk_equipment_attachments_driver_tenant", "equipment_current_attachments", "drivers",
            ["tenant_id", "driver_id"], ["tenant_id", "id"], ondelete="RESTRICT",
        )
        op.execute(
            sa.text(
                "CREATE UNIQUE INDEX uq_equipment_current_tenant_driver "
                "ON equipment_current_attachments (tenant_id, driver_id) WHERE driver_id IS NOT NULL"
            )
        )
