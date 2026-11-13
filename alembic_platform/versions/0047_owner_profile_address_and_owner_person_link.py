"""Owner profile address (billing copy of the owner's People record) and tenant -> owner person link.

Revision ID: 0047_owner_profile_address_link
Revises: 0046_platform_owner_profiles
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0047_owner_profile_address_link"
down_revision: Union[str, Sequence[str], None] = "0046_platform_owner_profiles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("platform_owner_profiles", sa.Column("address_street", sa.Text(), nullable=True))
    op.add_column("platform_owner_profiles", sa.Column("address_city", sa.String(length=100), nullable=True))
    op.add_column("platform_owner_profiles", sa.Column("address_region", sa.String(length=100), nullable=True))
    op.add_column("platform_owner_profiles", sa.Column("address_postal_code", sa.String(length=20), nullable=True))
    op.add_column("platform_owner_profiles", sa.Column("address_country", sa.String(length=10), nullable=True))
    op.add_column("platform_tenants", sa.Column("owner_person_user_id", sa.CHAR(length=24), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_tenants", "owner_person_user_id")
    op.drop_column("platform_owner_profiles", "address_country")
    op.drop_column("platform_owner_profiles", "address_postal_code")
    op.drop_column("platform_owner_profiles", "address_region")
    op.drop_column("platform_owner_profiles", "address_city")
    op.drop_column("platform_owner_profiles", "address_street")
