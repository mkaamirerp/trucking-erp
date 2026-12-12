"""Company email: many mailboxes per company, module mapping, person access (owner 2026-12-12).

Extends em01 (one mailbox per company, never deployed): the table becomes ``tenant_company_mailboxes`` (several rows per
company, active flag, description, provider, config_version / verified_version so a passed test is tied to the exact
settings, no plain-text encryption option) and two tables are added: ``tenant_company_email_mappings`` (purpose to
mailbox, same-company enforced by a composite foreign key) and ``tenant_company_mailbox_access`` (person to mailbox,
history kept). The password is still only in the platform secret store.

Revision ID: em02_company_mailboxes
Revises: em01_company_email_settings
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "em02_company_mailboxes"
down_revision = "em01_company_email_settings"
branch_labels = None
depends_on = None

PURPOSES = ("general", "onboarding", "hr", "dispatch", "payroll", "accounting", "management")


def upgrade() -> None:
    op.rename_table("tenant_company_email_settings", "tenant_company_mailboxes")
    op.execute("ALTER INDEX ix_tenant_company_email_settings_tenant_id RENAME TO ix_tenant_company_mailboxes_tenant_id")
    op.drop_constraint("uq_tenant_company_email_settings_tenant", "tenant_company_mailboxes", type_="unique")
    op.execute("ALTER TABLE tenant_company_mailboxes RENAME CONSTRAINT ck_tenant_company_email_status TO ck_tenant_company_mailboxes_status")
    op.drop_constraint("ck_tenant_company_email_encryption", "tenant_company_mailboxes", type_="check")
    # plain text is no longer offered: such a row (none exist outside development) must be saved and tested again
    op.execute("UPDATE tenant_company_mailboxes SET encryption = 'starttls', status = 'NOT_TESTED' WHERE encryption = 'none'")
    op.create_check_constraint("ck_tenant_company_mailboxes_encryption", "tenant_company_mailboxes", "encryption IN ('starttls', 'ssl')")

    op.add_column("tenant_company_mailboxes", sa.Column("description", sa.String(255), nullable=True))
    op.add_column("tenant_company_mailboxes", sa.Column("provider", sa.String(40), nullable=True))
    op.add_column("tenant_company_mailboxes", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("tenant_company_mailboxes", sa.Column("config_version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("tenant_company_mailboxes", sa.Column("verified_version", sa.Integer(), nullable=True))
    op.add_column("tenant_company_mailboxes", sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE tenant_company_mailboxes SET verified_version = 1, is_active = true, last_success_at = last_tested_at WHERE status = 'READY'")
    op.create_unique_constraint("uq_tenant_company_mailboxes_id_tenant", "tenant_company_mailboxes", ["id", "tenant_id"])
    op.create_index("uq_tenant_company_mailboxes_tenant_email", "tenant_company_mailboxes", ["tenant_id", sa.text("lower(sender_email)")], unique=True)

    op.create_table(
        "tenant_company_email_mappings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("mailbox_id", sa.Integer(), nullable=False),
        sa.Column("updated_by_user_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "purpose", name="uq_tenant_company_email_mappings_purpose"),
        sa.ForeignKeyConstraint(["mailbox_id", "tenant_id"], ["tenant_company_mailboxes.id", "tenant_company_mailboxes.tenant_id"],
                                name="fk_tenant_company_email_mappings_mailbox", ondelete="RESTRICT"),
        sa.CheckConstraint("purpose IN (" + ", ".join(f"'{p}'" for p in PURPOSES) + ")", name="ck_tenant_company_email_mappings_purpose"),
    )
    op.create_index("ix_tenant_company_email_mappings_tenant_id", "tenant_company_email_mappings", ["tenant_id"])

    op.create_table(
        "tenant_company_mailbox_access",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("mailbox_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("granted_by_user_id", sa.String(36), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", sa.String(36), nullable=True),
        sa.Column("revoke_reason", sa.String(40), nullable=True),
        sa.ForeignKeyConstraint(["mailbox_id", "tenant_id"], ["tenant_company_mailboxes.id", "tenant_company_mailboxes.tenant_id"],
                                name="fk_tenant_company_mailbox_access_mailbox", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                                name="fk_tenant_company_mailbox_access_person", ondelete="RESTRICT"),
    )
    op.create_index("ix_tenant_company_mailbox_access_tenant_id", "tenant_company_mailbox_access", ["tenant_id"])
    op.create_index("ix_tenant_company_mailbox_access_person", "tenant_company_mailbox_access", ["tenant_id", "person_id"])
    op.create_index("uq_tenant_company_mailbox_access_active", "tenant_company_mailbox_access", ["mailbox_id", "person_id"],
                    unique=True, postgresql_where=sa.text("revoked_at IS NULL"))


def downgrade() -> None:
    op.drop_table("tenant_company_mailbox_access")
    op.drop_table("tenant_company_email_mappings")
    if op.get_bind().execute(sa.text("SELECT 1 FROM tenant_company_mailboxes GROUP BY tenant_id HAVING count(*) > 1 LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: a company has more than one mailbox. Remove the extra mailboxes first.")
    op.drop_index("uq_tenant_company_mailboxes_tenant_email", table_name="tenant_company_mailboxes")
    op.drop_constraint("uq_tenant_company_mailboxes_id_tenant", "tenant_company_mailboxes", type_="unique")
    op.drop_constraint("ck_tenant_company_mailboxes_encryption", "tenant_company_mailboxes", type_="check")
    op.create_check_constraint("ck_tenant_company_email_encryption", "tenant_company_mailboxes", "encryption IN ('starttls', 'ssl', 'none')")
    op.execute("UPDATE tenant_company_mailboxes SET status = 'NOT_TESTED' WHERE verified_version IS DISTINCT FROM config_version")
    for column in ("last_success_at", "verified_version", "config_version", "is_active", "provider", "description"):
        op.drop_column("tenant_company_mailboxes", column)
    op.execute("ALTER TABLE tenant_company_mailboxes RENAME CONSTRAINT ck_tenant_company_mailboxes_status TO ck_tenant_company_email_status")
    op.execute("ALTER INDEX ix_tenant_company_mailboxes_tenant_id RENAME TO ix_tenant_company_email_settings_tenant_id")
    op.create_unique_constraint("uq_tenant_company_email_settings_tenant", "tenant_company_mailboxes", ["tenant_id"])
    op.rename_table("tenant_company_mailboxes", "tenant_company_email_settings")
