"""No-op x5 sibling of dw0_merge_tenant_heads_a1b2_x5 (heads already merged in x5 ancestry).

Revision ID: dw0_merge_tenant_heads_noop_x5
Revises: tenant_users_person_link_x5

Retired FMP sibling: dw0_merge_tenant_heads_a1b2_x5 (single tenant line).
"""

from __future__ import annotations

revision = "dw0_merge_tenant_heads_noop_x5"
down_revision = "tenant_users_person_link_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
