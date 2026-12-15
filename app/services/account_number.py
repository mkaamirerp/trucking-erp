"""Billing account number (owner 2026-12-15): T + the company id padded to 5 digits. Derived, never stored: the id is permanent and
never reused, so the number is fixed for life, also after closure. One helper, used by every response that shows a company."""
from __future__ import annotations


def account_number(tenant_id: int) -> str:
    return f"T{int(tenant_id):05d}"      # company 1 -> T00001, 12 -> T00012
