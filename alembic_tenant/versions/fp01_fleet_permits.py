"""Fleet Permits & Compliance: one new table (expiry date per document type per truck/trailer). Nothing else changes.

Revision ID: fp01_fleet_permits
Revises: wa01_whatsapp_test
"""
from alembic import op
import sqlalchemy as sa

revision = "fp01_fleet_permits"
down_revision = "wa01_whatsapp_test"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fleet_permits",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer, nullable=False),
        sa.Column("entity_type", sa.String(20), nullable=False),
        sa.Column("entity_id", sa.Integer, nullable=False),
        sa.Column("permit_type", sa.String(100), nullable=False),
        sa.Column("expiry_date", sa.Date),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "entity_type", "entity_id", "permit_type", name="uq_fleet_permits_unit_type"),
    )
    op.create_index("ix_fleet_permits_tenant_id", "fleet_permits", ["tenant_id"])
    op.create_index("ix_fleet_permits_entity", "fleet_permits", ["entity_type", "entity_id"])


def downgrade() -> None:
    op.drop_table("fleet_permits")
