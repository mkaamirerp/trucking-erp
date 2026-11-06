"""D1 physical dedupe — drop directory contact copies from ``drivers`` (FMP / x5 siblings).

Canonical contact lives on ``people`` when ``drivers.person_id`` is set.
Operational projection keeps license / hire / active flags until later slices.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

CONTACT_COLUMNS = ("first_name", "last_name", "email", "phone")


def upgrade_drop_drivers_contact_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("drivers")}
    for name in CONTACT_COLUMNS:
        if name in cols:
            op.drop_column("drivers", name)


def downgrade_drop_drivers_contact_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("drivers")}
    if "first_name" not in cols:
        op.add_column(
            "drivers",
            sa.Column("first_name", sa.String(length=100), nullable=False, server_default="—"),
        )
    if "last_name" not in cols:
        op.add_column(
            "drivers",
            sa.Column("last_name", sa.String(length=100), nullable=False, server_default="—"),
        )
    if "email" not in cols:
        op.add_column("drivers", sa.Column("email", sa.String(length=255), nullable=True))
    if "phone" not in cols:
        op.add_column("drivers", sa.Column("phone", sa.String(length=50), nullable=True))
    op.execute(sa.text("ALTER TABLE drivers ALTER COLUMN first_name DROP DEFAULT"))
    op.execute(sa.text("ALTER TABLE drivers ALTER COLUMN last_name DROP DEFAULT"))
