"""People: payees.person_id (role-neutral payee lookup, sheet #12 Part B).

Revision ID: pp12_payees_person_id
Revises: fr04_fleet_unit_history_normalize

Adds a nullable payees.person_id with a tenant-scoped composite FK to people and one payee per person per tenant.
Backfills from drivers.person_id via drivers.payee_id (lowest drivers.id wins if a payee or a person repeats).
drivers.payee_id is left untouched. Idempotent; never drops or rewrites existing data.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp12_payees_person_id"
down_revision = "fr04_fleet_unit_history_normalize"
branch_labels = None
depends_on = None

FK = "fk_payees_tenant_person_to_people"
UQ = "uq_payees_tenant_person_id"


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = {c["name"] for c in insp.get_columns("payees")}
    if "person_id" not in cols:
        op.add_column("payees", sa.Column("person_id", sa.BigInteger(), nullable=True))
    if FK not in {f["name"] for f in insp.get_foreign_keys("payees")}:
        op.create_foreign_key(
            FK, "payees", "people", ["tenant_id", "person_id"], ["tenant_id", "id"], ondelete="RESTRICT"
        )
    op.execute(
        """
        UPDATE payees p SET person_id = x.person_id
        FROM (
            SELECT DISTINCT ON (person_id) tenant_id, person_id, payee_id
            FROM drivers
            WHERE payee_id IS NOT NULL AND person_id IS NOT NULL
            ORDER BY person_id, id
        ) x
        WHERE p.id = x.payee_id AND p.tenant_id = x.tenant_id AND p.person_id IS NULL
          AND NOT EXISTS (SELECT 1 FROM payees q WHERE q.tenant_id = p.tenant_id AND q.person_id = x.person_id)
        """
    )
    op.execute(
        f"CREATE UNIQUE INDEX IF NOT EXISTS {UQ} ON payees (tenant_id, person_id) WHERE person_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {UQ}")
    op.drop_constraint(FK, "payees", type_="foreignkey")
    op.drop_column("payees", "person_id")
