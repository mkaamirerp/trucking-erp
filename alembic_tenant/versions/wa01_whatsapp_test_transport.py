"""WhatsApp test transport: account settings and message history (two new tables; nothing else changes).

Revision ID: wa01_whatsapp_test
Revises: em03_email_foundation
"""
from alembic import op
import sqlalchemy as sa

revision = "wa01_whatsapp_test"
down_revision = "em03_email_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_accounts",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("tenant_id", sa.Integer, nullable=False),
        sa.Column("phone_number_id", sa.String(32), nullable=False),
        sa.Column("waba_id", sa.String(32), nullable=False),
        sa.Column("test_recipient", sa.String(20), nullable=False),
        sa.Column("api_version", sa.String(8), nullable=False),
        sa.Column("secret_name", sa.String(255), nullable=False),
        sa.Column("secret_version", sa.Integer, nullable=False),
        sa.Column("webhook_verified_at", sa.DateTime(timezone=True)),
        sa.Column("updated_by_user_id", sa.BigInteger),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_whatsapp_accounts_tenant"),
    )
    op.create_table(
        "whatsapp_messages",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("tenant_id", sa.Integer, nullable=False),
        sa.Column("direction", sa.String(3), nullable=False),
        sa.Column("peer_number", sa.String(20), nullable=False),
        sa.Column("message_type", sa.String(20), nullable=False),
        sa.Column("body", sa.Text),
        sa.Column("provider_message_id", sa.String(255)),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("error", sa.String(255)),
        sa.Column("sent_by_user_id", sa.BigInteger),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("status_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("tenant_id", "provider_message_id", name="uq_whatsapp_messages_provider_id"),
        sa.CheckConstraint("direction IN ('out','in')", name="ck_whatsapp_messages_direction"),
    )
    op.create_index("ix_whatsapp_messages_tenant_id", "whatsapp_messages", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("whatsapp_messages")
    op.drop_table("whatsapp_accounts")
