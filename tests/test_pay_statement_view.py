"""The statement page follows the approved design and shows each Person only what concerns them."""
from app.services.pay_statement_view import render_statement_html

RUN = {"period_start": "2026-12-06", "period_end": "2026-12-06"}


def _statement(worker_type, method, lines, conversions=(), payout=None):
    load = {"id": 1, "load_number": "Dec-26-0001", "broker_ref": "16481", "currency": "USD", "customer_rate": 1300.0,
            "stops": [{"type": "PICKUP", "facility": "Acme", "city": "Ravena", "state": "NY", "date": None, "appointment": "2026-12-07"}]}
    trip = {"trip_number": "DM1", "truck_unit": "112", "trailer_unit": "1003", "hours": 0, "loads_detail": [load], "miles_detail": []}
    return {"id": 7, "name": "Sofia Marin", "terms": {"worker_type": worker_type, "method": method, "currency": "CAD", "percent_paid": "0.93"},
            "records": {"trips": [trip]}, "lines": lines, "blockers": ["Rates are not recorded as owner-confirmed. Draft only, not for payment."],
            "settlement": {"payout": payout or {}, "shortfall": {}, "conversions": list(conversions)}}


def test_company_employee_statement_has_no_fuel_tolls_or_company_expenses_and_no_internal_ids():
    line = {"kind": "earning", "source_module": "work_hours", "source_id": 99, "description": "Hours DM1 2026-12-06 06:00 to 14:30 UTC",
            "quantity": 8.5, "rate": 25.0, "amount": 212.5, "currency": "CAD"}
    fuel = {"kind": "deduction", "source_module": "fuel_transaction", "source_id": 5, "description": "DF", "quantity": None,
            "rate": None, "amount": 50.0, "currency": "CAD"}
    html = render_statement_html(_statement("EMPLOYEE", "HOURLY", [line, fuel], payout={"CAD": 212.5}), RUN)
    assert "Deductions" not in html and "Fuel" not in html and "Broker" not in html
    assert "212.50" in html and "Employee · Hourly" in html and "work_hours" not in html and "#99" not in html


def test_commission_statement_has_currency_columns_commission_and_covered_balance():
    lines = [
        {"kind": "earning", "source_module": "load_commission", "source_id": 1, "description": "x", "quantity": 1300.0, "rate": 0.93, "amount": 1209.0, "currency": "USD"},
        {"kind": "earning", "source_module": "load_commission", "source_id": 2, "description": "x", "quantity": 1450.0, "rate": 0.93, "amount": 1348.5, "currency": "CAD"},
        {"kind": "deduction", "source_module": "fuel_transaction", "source_id": 3, "description": "TA 2026-12-06", "quantity": None, "rate": None, "amount": 1420.0, "currency": "CAD"},
    ]
    cv = {"from": "USD", "to": "CAD", "from_amount": 52.15, "to_amount": 72.75}
    html = render_statement_html(_statement("OWNER_OPERATOR", "PERCENT_REVENUE", lines, [cv], {"USD": 1156.85}), RUN)
    for text in ("Company commission 7%", "−91.00", "−101.50", "CAD charges covered from USD", "1,156.85", "Broker # 16481"):
        assert text in html
