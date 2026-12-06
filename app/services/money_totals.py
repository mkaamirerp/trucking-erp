"""Money totals kept per currency. Amounts in different currencies are never added together."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal


def totals_per_currency(rows: Iterable[tuple[str | None, Decimal | None]]) -> list[dict[str, str | None]]:
    """(currency, amount) -> one total per currency. A currency of None means the source recorded none."""
    sums: dict[str | None, Decimal] = {}
    for currency, amount in rows:
        sums[currency] = sums.get(currency, Decimal("0")) + (amount or Decimal("0"))
    return [{"currency": c, "amount": format(v, "f")} for c, v in sorted(sums.items(), key=lambda kv: kv[0] or "")]
