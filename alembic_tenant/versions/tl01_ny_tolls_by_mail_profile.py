"""Allow the NY Tolls by Mail PDF profile on toll statement reviews.

Owner instruction docs/owner_instructions/2026-12-04-scenario-01-reset.md ("hyderate the tolls").
Downgrade refuses (by the old check) while a Tolls by Mail review exists.

Revision ID: tl01_ny_tolls_profile
Revises: cur01_currency_iso
"""
from __future__ import annotations

from alembic import op

revision = "tl01_ny_tolls_profile"
down_revision = "cur01_currency_iso"
branch_labels = None
depends_on = None

_NAME = "ck_toll_pdf_statement_review_profile_code"
_TABLE = "toll_pdf_statement_review"


def _check(codes: str) -> None:
    op.drop_constraint(_NAME, _TABLE, type_="check")
    op.create_check_constraint(_NAME, _TABLE, f"profile_code IN ({codes})")


def upgrade() -> None:
    _check("'EZPASS_WVPA_MONTHLY_STATEMENT_PDF', 'NY_TOLLS_BY_MAIL_BILL_PDF'")


def downgrade() -> None:
    _check("'EZPASS_WVPA_MONTHLY_STATEMENT_PDF'")
