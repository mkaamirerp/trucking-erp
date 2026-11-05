"""Shared DDL for people lifecycle status (FMP / x5 sibling revisions).

Slice 1: people.status ACTIVE|DISABLED as single lifecycle SoT;
retire people.is_active and unused people.onboarding_status;
nullable tenant-safe FK person_applications → people.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade_people_lifecycle_status() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    people_cols = {c["name"] for c in insp.get_columns("people")}

    if "status" not in people_cols:
        op.add_column(
            "people",
            sa.Column(
                "status",
                sa.String(length=16),
                nullable=True,
            ),
        )
        if "is_active" in people_cols:
            op.execute(
                sa.text(
                    "UPDATE people SET status = CASE "
                    "WHEN is_active IS TRUE THEN 'ACTIVE' ELSE 'DISABLED' END "
                    "WHERE status IS NULL"
                )
            )
        op.execute(sa.text("UPDATE people SET status = 'ACTIVE' WHERE status IS NULL"))
        op.alter_column(
            "people",
            "status",
            existing_type=sa.String(length=16),
            nullable=False,
            server_default="ACTIVE",
        )

    insp = sa.inspect(conn)
    ck_names = {c["name"] for c in insp.get_check_constraints("people")}
    if "ck_people_status_active_disabled" not in ck_names:
        op.create_check_constraint(
            "ck_people_status_active_disabled",
            "people",
            "status IN ('ACTIVE', 'DISABLED')",
        )

    insp = sa.inspect(conn)
    idx_names = {i["name"] for i in insp.get_indexes("people")}
    if "ix_people_tenant_status" not in idx_names:
        op.create_index("ix_people_tenant_status", "people", ["tenant_id", "status"])

    insp = sa.inspect(conn)
    idx_names = {i["name"] for i in insp.get_indexes("people")}
    if "ix_people_tenant_onboarding_status" in idx_names:
        op.drop_index("ix_people_tenant_onboarding_status", table_name="people")

    insp = sa.inspect(conn)
    people_cols = {c["name"] for c in insp.get_columns("people")}
    if "onboarding_status" in people_cols:
        op.drop_column("people", "onboarding_status")
    if "is_active" in people_cols:
        op.drop_column("people", "is_active")

    # Application → People FK (nullable person_id)
    insp = sa.inspect(conn)
    app_fks = {fk["name"] for fk in insp.get_foreign_keys("person_applications")}
    if "fk_person_applications_tenant_person_to_people" not in app_fks:
        # Clear orphans before FK (should be zero on healthy DBs)
        op.execute(
            sa.text(
                "UPDATE person_applications AS a SET person_id = NULL "
                "WHERE person_id IS NOT NULL AND NOT EXISTS ("
                "  SELECT 1 FROM people p "
                "  WHERE p.tenant_id = a.tenant_id AND p.id = a.person_id"
                ")"
            )
        )
        op.create_foreign_key(
            "fk_person_applications_tenant_person_to_people",
            "person_applications",
            "people",
            ["tenant_id", "person_id"],
            ["tenant_id", "id"],
            ondelete="RESTRICT",
        )


def downgrade_people_lifecycle_status() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    app_fks = {fk["name"] for fk in insp.get_foreign_keys("person_applications")}
    if "fk_person_applications_tenant_person_to_people" in app_fks:
        op.drop_constraint(
            "fk_person_applications_tenant_person_to_people",
            "person_applications",
            type_="foreignkey",
        )

    people_cols = {c["name"] for c in insp.get_columns("people")}
    if "is_active" not in people_cols:
        op.add_column(
            "people",
            sa.Column("is_active", sa.Boolean(), nullable=True),
        )
        if "status" in people_cols:
            op.execute(
                sa.text(
                    "UPDATE people SET is_active = (status = 'ACTIVE') WHERE is_active IS NULL"
                )
            )
        op.execute(sa.text("UPDATE people SET is_active = TRUE WHERE is_active IS NULL"))
        op.alter_column(
            "people",
            "is_active",
            existing_type=sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        )

    people_cols = {c["name"] for c in insp.get_columns("people")}
    if "onboarding_status" not in people_cols:
        op.add_column(
            "people",
            sa.Column(
                "onboarding_status",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'DRAFT'"),
            ),
        )
    idx_names = {i["name"] for i in insp.get_indexes("people")}
    if "ix_people_tenant_onboarding_status" not in idx_names:
        op.create_index(
            "ix_people_tenant_onboarding_status",
            "people",
            ["tenant_id", "onboarding_status"],
        )

    if "ix_people_tenant_status" in idx_names:
        op.drop_index("ix_people_tenant_status", table_name="people")

    ck_names = {c["name"] for c in insp.get_check_constraints("people")}
    if "ck_people_status_active_disabled" in ck_names:
        op.drop_constraint("ck_people_status_active_disabled", "people", type_="check")

    people_cols = {c["name"] for c in insp.get_columns("people")}
    if "status" in people_cols:
        op.drop_column("people", "status")
