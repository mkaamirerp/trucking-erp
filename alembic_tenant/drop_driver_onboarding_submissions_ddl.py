"""Drop legacy driver_onboarding_submissions (replaced by person_applications).

Shared DDL for FMP / x5 sibling revisions. Table has no app writers; demo is empty.
Fail closed if any rows remain so operators must migrate data first (none expected).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

TABLE = "driver_onboarding_submissions"
INDEXES = (
    "ix_driver_onboarding_submissions_person_id",
    "ix_driver_onboarding_submissions_tenant_created_at",
    "ix_driver_onboarding_submissions_tenant_status",
)


class DropDriverOnboardingSubmissionsError(RuntimeError):
    pass


def upgrade_drop_driver_onboarding_submissions() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if TABLE not in insp.get_table_names(schema="public"):
        return

    row_count = bind.execute(sa.text(f"SELECT COUNT(*) FROM {TABLE}")).scalar()
    row_count = int(row_count or 0)
    if row_count > 0:
        raise DropDriverOnboardingSubmissionsError(
            f"drop_driver_onboarding_submissions: refusing to drop {TABLE} — "
            f"{row_count} row(s) still present. Archive or migrate to person_applications, "
            "then re-run the pinned revision."
        )

    existing_indexes = {idx["name"] for idx in insp.get_indexes(TABLE, schema="public")}
    for name in INDEXES:
        if name in existing_indexes:
            op.drop_index(name, table_name=TABLE, schema="public")

    op.drop_table(TABLE, schema="public")


def downgrade_drop_driver_onboarding_submissions() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if TABLE in insp.get_table_names(schema="public"):
        return

    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), nullable=False),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False, server_default="driver_portal"),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("first_name", sa.Text(), nullable=False),
        sa.Column("last_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("address_street", sa.Text(), nullable=True),
        sa.Column("address_city", sa.Text(), nullable=True),
        sa.Column("address_region", sa.Text(), nullable=True),
        sa.Column("address_postal", sa.Text(), nullable=True),
        sa.Column("address_country", sa.Text(), nullable=True),
        sa.Column("driver_license_number", sa.Text(), nullable=True),
        sa.Column("license_region", sa.Text(), nullable=True),
        sa.Column("license_expiry", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("person_id", sa.BigInteger(), nullable=True),
        sa.Column("zip_code", sa.Text(), nullable=True),
        schema="public",
    )
    op.create_index(
        "ix_driver_onboarding_submissions_tenant_status",
        TABLE,
        ["tenant_id", "status"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_driver_onboarding_submissions_tenant_created_at",
        TABLE,
        ["tenant_id", sa.text("created_at DESC")],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_driver_onboarding_submissions_person_id",
        TABLE,
        ["person_id"],
        unique=False,
        schema="public",
    )
