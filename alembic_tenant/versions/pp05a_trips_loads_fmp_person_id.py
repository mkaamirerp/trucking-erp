"""Row 5 module 1: trips / loads / future_movement_plans driver_id -> person_id (rename sheet row 5, owner-approved).

Revision ID: pp05a_trips_loads_person_id
Revises: pp02_person_phones

Adds person_id (tenant-scoped composite FK to people, RESTRICT), fills it from drivers.person_id, drops driver_id
(+ its FK and index). A non-null driver_id whose driver has no person stops the migration (nothing lost silently).
Equipment, fuel and payroll keep their own driver_id until their modules. Downgrade restores driver_id from the
person's operational drivers row (lowest id) and stops if a person has none.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp05a_trips_loads_person_id"
down_revision = "pp02_person_phones"
branch_labels = None
depends_on = None

# table, old index, new index, new fk name
_TABLES = (
    ("trips", "ix_trips_tenant_id_driver_id", "ix_trips_tenant_id_person_id", "fk_trips_tenant_person_to_people"),
    ("loads", "ix_loads_driver_id", "ix_loads_person_id", "fk_loads_tenant_person_to_people"),
    ("future_movement_plans", None, "ix_fmp_person_id", "fk_fmp_tenant_person_to_people"),
)


def _drop_driver_fks(table: str) -> None:
    insp = sa.inspect(op.get_bind())
    for fk in insp.get_foreign_keys(table):
        if fk.get("constrained_columns") == ["driver_id"]:
            op.drop_constraint(fk["name"], table, type_="foreignkey")


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    for table, old_ix, new_ix, fk_name in _TABLES:
        if not insp.has_table(table):
            continue
        cols = {c["name"] for c in insp.get_columns(table)}
        if "person_id" not in cols:
            op.add_column(table, sa.Column("person_id", sa.BigInteger(), nullable=True))
        if "driver_id" in cols:
            missing = bind.execute(
                sa.text(
                    f"SELECT count(*) FROM {table} t LEFT JOIN drivers d ON d.id = t.driver_id "
                    "WHERE t.driver_id IS NOT NULL AND d.person_id IS NULL"
                )
            ).scalar()
            if missing:
                raise RuntimeError(f"{missing} {table} row(s) point at a driver without a person; fix them first.")
            bind.execute(
                sa.text(
                    f"UPDATE {table} t SET person_id = d.person_id FROM drivers d "
                    "WHERE d.id = t.driver_id AND t.person_id IS NULL"
                )
            )
            _drop_driver_fks(table)
            if old_ix:
                op.execute(sa.text(f'DROP INDEX IF EXISTS "{old_ix}"'))
            op.drop_column(table, "driver_id")
        if fk_name not in {f["name"] for f in sa.inspect(bind).get_foreign_keys(table)}:
            op.create_foreign_key(
                fk_name, table, "people", ["tenant_id", "person_id"], ["tenant_id", "id"], ondelete="RESTRICT"
            )
        op.execute(sa.text(f'CREATE INDEX IF NOT EXISTS "{new_ix}" ON {table} (' + ("tenant_id, person_id" if table == "trips" else "person_id") + ")"))
        insp = sa.inspect(bind)


def downgrade() -> None:
    bind = op.get_bind()
    for table, old_ix, new_ix, fk_name in _TABLES:
        insp = sa.inspect(bind)
        if not insp.has_table(table):
            continue
        cols = {c["name"] for c in insp.get_columns(table)}
        if "driver_id" not in cols:
            op.add_column(table, sa.Column("driver_id", sa.Integer(), nullable=True))
        if "person_id" in cols:
            missing = bind.execute(
                sa.text(
                    f"SELECT count(*) FROM {table} t WHERE t.person_id IS NOT NULL AND NOT EXISTS "
                    "(SELECT 1 FROM drivers d WHERE d.person_id = t.person_id AND d.tenant_id = t.tenant_id)"
                )
            ).scalar()
            if missing:
                raise RuntimeError(f"{missing} {table} row(s) have a person without a drivers row; cannot downgrade.")
            bind.execute(
                sa.text(
                    f"UPDATE {table} t SET driver_id = (SELECT min(d.id) FROM drivers d "
                    "WHERE d.person_id = t.person_id AND d.tenant_id = t.tenant_id) WHERE t.person_id IS NOT NULL"
                )
            )
            op.execute(sa.text(f'DROP INDEX IF EXISTS "{new_ix}"'))
            op.drop_constraint(fk_name, table, type_="foreignkey")
            op.drop_column(table, "person_id")
        op.create_foreign_key(f"{table}_driver_id_fkey", table, "drivers", ["driver_id"], ["id"], ondelete="SET NULL")
        if old_ix:
            op.create_index(old_ix, table, ["tenant_id", "driver_id"] if table == "trips" else ["driver_id"])
