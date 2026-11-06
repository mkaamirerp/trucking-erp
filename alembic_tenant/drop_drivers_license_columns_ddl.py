"""D2 physical dedupe — drop licence copies from ``drivers`` (FMP / x5 siblings).

Canonical driver licence facts live on ``driver_profiles`` (keyed by ``person_id``).
``drivers`` remains an operational FK map (payee, active, hire/term) until Checkpoint 6.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

LICENSE_COLUMNS = (
    "issuing_country",
    "issuing_region",
    "license_number",
    "license_class",
    "license_issue_date",
    "license_expiry_date",
)


def upgrade_drop_drivers_license_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("drivers")}
    for name in LICENSE_COLUMNS:
        if name in cols:
            op.drop_column("drivers", name)


def downgrade_drop_drivers_license_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("drivers")}
    if "issuing_country" not in cols:
        op.add_column("drivers", sa.Column("issuing_country", sa.String(length=10), nullable=True))
    if "issuing_region" not in cols:
        op.add_column("drivers", sa.Column("issuing_region", sa.String(length=100), nullable=True))
    if "license_number" not in cols:
        op.add_column("drivers", sa.Column("license_number", sa.String(length=100), nullable=True))
    if "license_class" not in cols:
        op.add_column("drivers", sa.Column("license_class", sa.String(length=50), nullable=True))
    if "license_issue_date" not in cols:
        op.add_column("drivers", sa.Column("license_issue_date", sa.Date(), nullable=True))
    if "license_expiry_date" not in cols:
        op.add_column("drivers", sa.Column("license_expiry_date", sa.Date(), nullable=True, index=True))
