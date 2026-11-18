"""Row 5 module 3: fuel tables driver_id -> person_id (rename sheet row 5, owner-approved).

Revision ID: pp05c_fuel_person_id
Revises: pp05b_equipment_person_id

fuel_transactions.driver_id and fuel_card_account_assignments.driver_id become person_id (tenant-scoped composite FK
to people, RESTRICT). fuel_transaction_financial_event.previous_driver_id / new_driver_id become previous_person_id /
new_person_id (append-only history: converted in place, no FK). Values are converted through drivers.person_id; a
value whose driver has no person stops the migration (financial history is never dropped or guessed). Downgrade
restores driver ids from the person's drivers row (lowest id) and stops if a person has none.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp05c_fuel_person_id"
down_revision = "pp05b_equipment_person_id"
branch_labels = None
depends_on = None

# table, old column, new column, fk name (None = no FK)
_COLS = (
    ("fuel_transactions", "driver_id", "person_id", "fk_fuel_transactions_tenant_person_to_people"),
    ("fuel_card_account_assignments", "driver_id", "person_id", "fk_fuel_card_assignments_tenant_person_to_people"),
    ("fuel_transaction_financial_event", "previous_driver_id", "previous_person_id", None),
    ("fuel_transaction_financial_event", "new_driver_id", "new_person_id", None),
)


def _has(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return insp.has_table(table) and column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    for table, old, new, fk in _COLS:
        if not _has(table, old):
            continue
        missing = bind.execute(
            sa.text(
                f"SELECT count(*) FROM {table} t LEFT JOIN drivers d ON d.tenant_id = t.tenant_id AND d.id = t.{old} "
                f"WHERE t.{old} IS NOT NULL AND d.person_id IS NULL"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} {table}.{old} value(s) point at a driver without a person; fix them first.")
        op.add_column(table, sa.Column(new, sa.BigInteger(), nullable=True))
        bind.execute(
            sa.text(
                f"UPDATE {table} t SET {new} = d.person_id FROM drivers d "
                f"WHERE d.tenant_id = t.tenant_id AND d.id = t.{old}"
            )
        )
        op.drop_column(table, old)
        if fk:
            op.create_foreign_key(fk, table, "people", ["tenant_id", new], ["tenant_id", "id"], ondelete="RESTRICT")


def downgrade() -> None:
    bind = op.get_bind()
    for table, old, new, fk in _COLS:
        if not _has(table, new):
            continue
        missing = bind.execute(
            sa.text(
                f"SELECT count(*) FROM {table} t WHERE t.{new} IS NOT NULL AND NOT EXISTS "
                f"(SELECT 1 FROM drivers d WHERE d.tenant_id = t.tenant_id AND d.person_id = t.{new})"
            )
        ).scalar()
        if missing:
            raise RuntimeError(f"{missing} {table}.{new} value(s) have a person without a drivers row.")
        op.add_column(table, sa.Column(old, sa.Integer(), nullable=True))
        bind.execute(
            sa.text(
                f"UPDATE {table} t SET {old} = (SELECT min(d.id) FROM drivers d "
                f"WHERE d.tenant_id = t.tenant_id AND d.person_id = t.{new}) WHERE t.{new} IS NOT NULL"
            )
        )
        if fk:
            op.drop_constraint(fk, table, type_="foreignkey")
        op.drop_column(table, new)
