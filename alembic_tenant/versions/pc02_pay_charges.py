"""Charges Payroll adds to a Person, with balances (owner 2026-12-10, Payroll MASTER 3G-1).

New tenant tables pay_charge_types and pay_charges; pay_statement_lines.charge_id links each amount taken to its charge.
A new kind of charge is a new row, never a new column. Paid and balance are calculated from the lines, never stored.
Additive only: no existing row changes.

Revision ID: pc02_pay_charges
Revises: ag01_agreement_tables
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pc02_pay_charges"
down_revision = "ag01_agreement_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pay_charge_types",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_pay_charge_types_tenant_id_id"),
    )
    op.create_index("uq_pay_charge_types_name", "pay_charge_types", ["tenant_id", sa.text("lower(name)")], unique=True)
    op.create_table(
        "pay_charges",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("charge_type_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("total", sa.Numeric(14, 2), nullable=False),
        sa.Column("per_pay", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", sa.Integer(), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.UniqueConstraint("tenant_id", "id", name="uq_pay_charges_tenant_id_id"),
        sa.ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                                name="fk_pay_charges_person_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "charge_type_id"], ["pay_charge_types.tenant_id", "pay_charge_types.id"],
                                name="fk_pay_charges_type_tenant", ondelete="RESTRICT"),
        sa.CheckConstraint("total > 0", name="ck_pay_charges_total_positive"),
        sa.CheckConstraint("per_pay > 0 AND per_pay <= total", name="ck_pay_charges_per_pay"),
        sa.CheckConstraint("currency IN ('CAD', 'USD')", name="ck_pay_charges_currency_iso"),
    )
    op.create_index("ix_pay_charges_tenant_person", "pay_charges", ["tenant_id", "person_id"])
    op.add_column("pay_statement_lines", sa.Column("charge_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_pay_statement_lines_charge_tenant", "pay_statement_lines", "pay_charges",
                          ["tenant_id", "charge_id"], ["tenant_id", "id"], ondelete="RESTRICT")
    op.create_index("ix_pay_statement_lines_charge", "pay_statement_lines", ["tenant_id", "charge_id"])


def downgrade() -> None:
    op.drop_index("ix_pay_statement_lines_charge", "pay_statement_lines")
    op.drop_constraint("fk_pay_statement_lines_charge_tenant", "pay_statement_lines", type_="foreignkey")
    op.drop_column("pay_statement_lines", "charge_id")
    op.drop_table("pay_charges")
    op.drop_table("pay_charge_types")
