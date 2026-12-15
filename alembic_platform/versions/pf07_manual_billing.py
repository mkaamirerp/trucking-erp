"""Manual billing (owner 2026-12-15: manual payment first, Stripe later): agreed terms, invoices, payments, allocations, seller details.

platform_subscription_terms   append-only agreed terms per company: package, interval, price (catalogue or custom), trucks, seats,
                              discount (percent and/or fixed), tax rate. The newest row is the current agreement; old rows are history.
platform_invoices             issued invoices (frozen lines and amounts). Never edited; a mistake is voided with a reason.
platform_payments             money actually received (PAYMENT) and linked REVERSAL rows. Never edited or deleted.
platform_payment_allocations  which payment paid how much of which invoice (negative rows undo an allocation on reversal).
platform_billing_seller       one row: who is selling, address, tax number, how to pay, invoice footer.
platform_subscriptions        + access_through (date full access is guaranteed until, before grace) and activated_at.
Additive only; no existing row is changed. Invoice numbers come from the sequence platform_invoice_no_seq.

Revision ID: pf07_manual_billing
Revises: pf06_admin_session_version
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf07_manual_billing"
down_revision = "pf06_admin_session_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_subscription_terms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("package_code", sa.String(30), nullable=False),
        sa.Column("billing_interval", sa.String(10), nullable=False),
        sa.Column("base_cents", sa.Integer(), nullable=False),
        sa.Column("price_source", sa.String(10), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.Column("discount_bps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discount_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tax_rate_bps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("catalogue_version_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("billing_interval in ('MONTHLY','ANNUAL')", name="ck_platform_terms_interval"),
        sa.CheckConstraint("price_source in ('CATALOGUE','CUSTOM')", name="ck_platform_terms_source"),
        sa.CheckConstraint("base_cents >= 0 and units >= 0 and seats >= 0 and discount_cents >= 0 and discount_bps between 0 and 10000 "
                           "and tax_rate_bps between 0 and 3000", name="ck_platform_terms_ranges"),
    )
    op.create_index("ix_platform_subscription_terms_tenant_id", "platform_subscription_terms", ["tenant_id", "id"])
    op.execute("CREATE SEQUENCE platform_invoice_no_seq START 1")
    op.create_table(
        "platform_invoices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_no", sa.String(30), nullable=False),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("terms_id", sa.Integer(), sa.ForeignKey("platform_subscription_terms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("lines", sa.Text(), nullable=False),
        sa.Column("subtotal_cents", sa.Integer(), nullable=False),
        sa.Column("discount_cents", sa.Integer(), nullable=False),
        sa.Column("tax_cents", sa.Integer(), nullable=False),
        sa.Column("total_cents", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("issued_by", sa.String(255), nullable=False),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("voided_by", sa.String(255), nullable=True),
        sa.Column("void_reason", sa.Text(), nullable=True),
        sa.UniqueConstraint("invoice_no", name="uq_platform_invoices_no"),
        sa.CheckConstraint("status in ('ISSUED','PAID','VOID')", name="ck_platform_invoices_status"),
        sa.CheckConstraint("total_cents >= 0 and subtotal_cents >= 0 and discount_cents >= 0 and tax_cents >= 0 and period_end > period_start",
                           name="ck_platform_invoices_amounts"),
    )
    op.create_index("ix_platform_invoices_tenant_id", "platform_invoices", ["tenant_id", "period_start"])
    op.create_index("uq_platform_invoices_one_per_period", "platform_invoices", ["tenant_id", "period_start"], unique=True,
                    postgresql_where=sa.text("status <> 'VOID'"))
    op.create_table(
        "platform_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("method", sa.String(12), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("payer", sa.String(255), nullable=True),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reverses_payment_id", sa.Integer(), sa.ForeignKey("platform_payments.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("reverse_reason", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(80), nullable=True),
        sa.UniqueConstraint("idempotency_key", name="uq_platform_payments_idempotency"),
        sa.UniqueConstraint("reverses_payment_id", name="uq_platform_payments_one_reversal"),
        sa.CheckConstraint("kind in ('PAYMENT','REVERSAL')", name="ck_platform_payments_kind"),
        sa.CheckConstraint("method in ('ETRANSFER','BANK','CASH','CHEQUE','OTHER')", name="ck_platform_payments_method"),
        sa.CheckConstraint("amount_cents > 0", name="ck_platform_payments_positive"),
    )
    op.create_index("ix_platform_payments_tenant_id", "platform_payments", ["tenant_id", "id"])
    op.create_table(
        "platform_payment_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("platform_payments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount_cents <> 0", name="ck_platform_alloc_nonzero"),
    )
    op.create_index("ix_platform_payment_allocations_invoice_id", "platform_payment_allocations", ["invoice_id"])
    op.create_table(
        "platform_billing_seller",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("legal_name", sa.String(200), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("tax_number", sa.String(60), nullable=True),
        sa.Column("payment_instructions", sa.Text(), nullable=True),
        sa.Column("invoice_footer", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.String(255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_platform_billing_seller_single"),
    )
    op.add_column("platform_subscriptions", sa.Column("access_through", sa.Date(), nullable=True))
    op.add_column("platform_subscriptions", sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_subscriptions", "activated_at")
    op.drop_column("platform_subscriptions", "access_through")
    op.drop_table("platform_billing_seller")
    op.drop_index("ix_platform_payment_allocations_invoice_id", table_name="platform_payment_allocations")
    op.drop_table("platform_payment_allocations")
    op.drop_index("ix_platform_payments_tenant_id", table_name="platform_payments")
    op.drop_table("platform_payments")
    op.drop_index("uq_platform_invoices_one_per_period", table_name="platform_invoices")
    op.drop_index("ix_platform_invoices_tenant_id", table_name="platform_invoices")
    op.drop_table("platform_invoices")
    op.execute("DROP SEQUENCE platform_invoice_no_seq")
    op.drop_index("ix_platform_subscription_terms_tenant_id", table_name="platform_subscription_terms")
    op.drop_table("platform_subscription_terms")
