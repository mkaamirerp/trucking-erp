"""people_hire_packets: immutable approved-application snapshot (FMP / x5 siblings)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


def _table_exists(conn: sa.Connection, name: str) -> bool:
    return name in sa.inspect(conn).get_table_names(schema="public")


def upgrade_people_hire_packets() -> None:
    conn = op.get_bind()
    if _table_exists(conn, "people_hire_packets"):
        return

    op.create_table(
        "people_hire_packets",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("source_application_id", sa.BigInteger(), nullable=False),
        sa.Column("application_type", sa.String(length=50), nullable=True),
        sa.Column("requested_role_code", sa.String(length=50), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_user_id", sa.Integer(), nullable=True),
        sa.Column("packet", JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_people_hire_packets_person",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "source_application_id",
            name="uq_people_hire_packets_tenant_source_application",
        ),
        schema="public",
    )
    op.create_index(
        "ix_people_hire_packets_tenant_person",
        "people_hire_packets",
        ["tenant_id", "person_id"],
        unique=False,
        schema="public",
    )


def downgrade_people_hire_packets() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "people_hire_packets"):
        return
    op.drop_index("ix_people_hire_packets_tenant_person", table_name="people_hire_packets", schema="public")
    op.drop_table("people_hire_packets", schema="public")
