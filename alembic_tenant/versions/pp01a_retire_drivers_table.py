"""Row 1: retire the `drivers` table (owner decision 2026-11-19: payroll may break, it is not built).

Revision ID: pp01a_retire_drivers_table
Revises: pp23a_drop_load_lab_tables

Payroll tables pay_profiles, pay_entries and pay_run_items point at drivers.id. They are converted to person_id
(composite FK to people, RESTRICT; pay_run_items stays nullable because the model no longer writes it) through
drivers.person_id; a row whose driver has no person stops the migration. Then `drivers` is dropped. Roster, payee and
dates already live on people / payees (payees.person_id, people.hire_date, people.termination_date).

Downgrade recreates `drivers` (one row per person holding a DRIVER role; active = person ACTIVE and not terminated)
and converts the payroll columns back. Payee links (drivers.payee_id) are not restored.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp01a_retire_drivers_table"
down_revision = "pp23a_drop_load_lab_tables"
branch_labels = None
depends_on = None

# table, old fk name, new fk name, new column nullable
_PAYROLL = (
    ("pay_profiles", "pay_profiles_driver_id_fkey", "fk_pay_profiles_tenant_person_to_people", False),
    ("pay_entries", "pay_entries_driver_id_fkey", "fk_pay_entries_tenant_person_to_people", False),
    ("pay_run_items", "pay_run_items_driver_id_fkey", "fk_pay_run_items_tenant_person_to_people", True),
)


# (index name, columns, unique) with the person column / with the driver column
_INDEXES = {
    "pay_profiles": [
        ("ix_pay_profiles_tenant_person", ["tenant_id", "{c}"], False, "ix_pay_profiles_tenant_driver"),
    ],
    "pay_entries": [
        ("ix_pay_entries_tenant_person", ["tenant_id", "{c}"], False, "ix_pay_entries_tenant_driver"),
        (
            "uq_pay_entries_unique",
            ["tenant_id", "{c}", "entry_type", "work_date", "reference_code"],
            True,
            "uq_pay_entries_unique",
        ),
    ],
    "pay_run_items": [("ix_pay_run_items_person", ["pay_run_id", "{c}"], False, "ix_pay_run_items_driver")],
}


def _make_indexes(table: str, col: str, *, to_person: bool) -> None:
    for person_name, cols, unique, driver_name in _INDEXES[table]:
        name = person_name if to_person else driver_name
        op.create_index(name, table, [col if c == "{c}" else c for c in cols], unique=unique)


def _has(table: str, column: str | None = None) -> bool:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(table):
        return False
    return column is None or column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if _has("drivers"):
        for table, old_fk, new_fk, nullable in _PAYROLL:
            if not _has(table, "driver_id"):
                continue
            missing = bind.execute(
                sa.text(
                    f"SELECT count(*) FROM {table} t LEFT JOIN drivers d "
                    "ON d.tenant_id = t.tenant_id AND d.id = t.driver_id WHERE d.person_id IS NULL"
                )
                if _has(table, "tenant_id")
                else sa.text(
                    f"SELECT count(*) FROM {table} t LEFT JOIN drivers d ON d.id = t.driver_id "
                    "WHERE d.person_id IS NULL"
                )
            ).scalar()
            if missing:
                raise RuntimeError(f"{missing} {table} row(s) belong to a driver without a person.")
    for table, old_fk, new_fk, nullable in _PAYROLL:
        if not _has(table, "driver_id"):
            continue
        op.add_column(table, sa.Column("person_id", sa.BigInteger(), nullable=True))
        bind.execute(
            sa.text(f"UPDATE {table} t SET person_id = d.person_id FROM drivers d WHERE d.id = t.driver_id")
        )
        op.execute(sa.text(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {old_fk}"))
        op.drop_column(table, "driver_id")
        if not nullable:
            op.alter_column(table, "person_id", nullable=False)
        if _has(table, "tenant_id"):
            op.create_foreign_key(
                new_fk, table, "people", ["tenant_id", "person_id"], ["tenant_id", "id"], ondelete="RESTRICT"
            )
        _make_indexes(table, "person_id", to_person=True)
    op.execute(sa.text("DROP TABLE IF EXISTS drivers"))


def downgrade() -> None:
    bind = op.get_bind()
    op.create_table(
        "drivers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False, index=True),
        sa.Column("payee_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("termination_date", sa.Date(), nullable=True),
        sa.Column("person_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_drivers_tenant_id_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
            name="fk_drivers_tenant_person_to_people", ondelete="SET NULL",
        ),
        *(
            [sa.ForeignKeyConstraint(["payee_id"], ["payees.id"], name="drivers_payee_id_fkey", ondelete="RESTRICT")]
            if _has("payees")
            else []
        ),
    )
    op.create_index("ix_drivers_person_id", "drivers", ["person_id"])
    op.create_unique_constraint("drivers_payee_id_key", "drivers", ["payee_id"])
    bind.execute(
        sa.text(
            "INSERT INTO drivers (tenant_id, person_id, is_active, hire_date, termination_date) "
            "SELECT p.tenant_id, p.id, (p.status = 'ACTIVE' AND p.termination_date IS NULL), p.hire_date, "
            "p.termination_date FROM people p WHERE EXISTS (SELECT 1 FROM person_roles r "
            "WHERE r.tenant_id = p.tenant_id AND r.person_id = p.id AND upper(r.role_code) = 'DRIVER')"
        )
    )
    for table, old_fk, new_fk, nullable in _PAYROLL:
        if not _has(table, "person_id"):
            continue
        op.add_column(table, sa.Column("driver_id", sa.Integer(), nullable=True))
        bind.execute(
            sa.text(f"UPDATE {table} t SET driver_id = d.id FROM drivers d WHERE d.person_id = t.person_id")
        )
        for person_name, _cols, _u, _d in _INDEXES[table]:
            op.execute(sa.text(f"DROP INDEX IF EXISTS {person_name}"))
        if _has(table, "tenant_id"):
            op.drop_constraint(new_fk, table, type_="foreignkey")
        op.drop_column(table, "person_id")
        if not nullable:
            op.alter_column(table, "driver_id", nullable=False)
        op.create_foreign_key(old_fk, table, "drivers", ["driver_id"], ["id"], ondelete="CASCADE")
        _make_indexes(table, "driver_id", to_person=False)
