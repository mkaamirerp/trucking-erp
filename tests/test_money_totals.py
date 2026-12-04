from decimal import Decimal

from app.services.money_totals import totals_per_currency


def test_currencies_are_never_added_together() -> None:
    rows = [("USD", Decimal("600.00")), ("CAD", Decimal("200.00")), ("USD", Decimal("1.50")), (None, Decimal("40"))]
    assert totals_per_currency(rows) == [
        {"currency": None, "amount": "40"},
        {"currency": "CAD", "amount": "200.00"},
        {"currency": "USD", "amount": "601.50"},
    ]
