"""People: unique non-empty email per tenant (normalized lower(trim)).

Applied by ``people_email_unique_{fmp,x5}`` tenant revisions.
"""

from __future__ import annotations

from alembic import op


def upgrade_people_email_unique() -> None:
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_people_tenant_email_norm
        ON people (tenant_id, lower(btrim(email)))
        WHERE coalesce(btrim(email), '') <> '';
        """
    )


def downgrade_people_email_unique() -> None:
    op.execute("DROP INDEX IF EXISTS uq_people_tenant_email_norm")
