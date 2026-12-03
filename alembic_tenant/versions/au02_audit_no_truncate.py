"""audit_events refuses TRUNCATE too (P1-10): the row trigger of au01 does not fire for it.

Revision ID: au02_audit_no_truncate
Revises: fo01_fuel_owner_person
"""
from __future__ import annotations

from alembic import op

revision = "au02_audit_no_truncate"
down_revision = "fo01_fuel_owner_person"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # au01's function only raises (TG_OP is 'TRUNCATE' here), so it serves a statement trigger as well.
    op.execute(
        "CREATE TRIGGER trg_audit_events_no_truncate BEFORE TRUNCATE ON public.audit_events "
        "FOR EACH STATEMENT EXECUTE FUNCTION public.audit_events_append_only()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_audit_events_no_truncate ON public.audit_events")
