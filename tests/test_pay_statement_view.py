"""Statements follow the approved mockups A, B and C (docs/payroll/pay-statements-v1.html)."""
from app.services.pay_statement_view import render_run_html, render_statement_html

RUN = {"id": 3, "period_start": "2026-11-16", "period_end": "2026-11-29", "voided": False}
LOAD = {"id": 1, "load_number": "Nov-26-0001", "broker_ref": "16481", "currency": "USD", "customer_rate": 1300.0,
        "stops": [{"type": "PICKUP", "facility": "Acme", "city": "Ravena", "state": "NY", "date": None, "appointment": "2026-11-18"},
                  {"type": "DELIVERY", "facility": "Janitors Supply", "city": "Erie", "state": "PA", "date": None, "appointment": "2026-11-19"}]}


def _st(worker_type, method, lines, terms=None, conversions=(), payout=None, miles=()):
    trip = {"trip_number": "DM1", "truck_unit": "112", "trailer_unit": "1003", "hours": 8.5, "loads_detail": [LOAD],
            "miles_detail": list(miles)}
    base = {"worker_type": worker_type, "method": method, "currency": "CAD", "percent_paid": "0.93", "cpm_loaded": "0.65",
            "cpm_empty": "0.55", "hourly_rate": "25.00", "payday": "2026-12-11"}
    return {"id": 7, "name": "Sofia Marin", "employee_number": 304, "terms": {**base, **(terms or {})},
            "records": {"trips": [trip]}, "lines": lines, "blockers": ["Draft warning"],
            "settlement": {"payout": payout or {}, "shortfall": {}, "conversions": list(conversions)}}


def _earn(desc, qty, rate, amount, cur="CAD"):
    return {"kind": "earning", "source_module": "trip_miles", "source_id": 1, "description": desc, "quantity": qty,
            "rate": rate, "amount": amount, "currency": cur}


def test_b_company_driver_has_no_fuel_tolls_ids_or_warnings_inside_the_statement():
    lines = [_earn("DM1 loaded miles, Load X", 236.0, 0.65, 153.4), _earn("DM1 empty miles", 18.0, 0.55, 9.9)]
    miles = [{"id": 5, "load_id": 1, "movement": "loaded", "miles": 236.0, "origin": "a", "destination": "b"},
             {"id": 6, "load_id": None, "movement": "empty", "miles": 18.0, "origin": "b", "destination": "c"}]
    html = render_statement_html(_st("EMPLOYEE", "CPM", lines, miles=miles), RUN)
    assert "Company driver \u00b7 $0.65 loaded / $0.55 empty per mile" in html and "Pay statement ST-0007" in html
    assert "236.00 mi \u00b7 18.00 empty" in html and "Sofia Marin \u00b7 E304" in html
    for text in ("Fuel", "Tolls", "Broker", "Draft warning", "trip_miles", "USD"):
        assert text not in html
    assert "Fri Dec 11, 2026" in html and "Read-only. Fix at the source" in html


def test_c_driver_inc_shows_none_for_deductions_and_pays_the_corporation():
    lines = [_earn("DM1 loaded miles, Load X", 520.0, 0.70, 364.0)]
    html = render_statement_html(_st("DRIVER_INC", "CPM", lines, terms={"corporation": "Mehta Transport Services Inc."}), RUN)
    assert "None \u00b7 Driver Inc./LLC agreement has no deductions" in html
    assert "Payout to Mehta Transport Services Inc." in html and "Mehta Transport Services Inc. \u00b7 O304" in html


def test_a_commission_has_currency_columns_commission_and_one_conversion_line():
    lines = [
        {"kind": "earning", "source_module": "load_commission", "source_id": 1, "description": "x", "quantity": 1300.0, "rate": 0.93, "amount": 1209.0, "currency": "USD"},
        {"kind": "earning", "source_module": "load_commission", "source_id": 2, "description": "x", "quantity": 1450.0, "rate": 0.93, "amount": 1348.5, "currency": "CAD"},
        {"kind": "deduction", "source_module": "fuel_transaction", "source_id": 3, "description": "TA 2026-11-21", "quantity": None, "rate": None, "amount": 1420.0, "currency": "CAD"},
    ]
    cv = {"from": "USD", "to": "CAD", "from_amount": 52.15, "to_amount": 72.75}
    html = render_statement_html(_st("OWNER_OPERATOR", "PERCENT_REVENUE", lines, conversions=[cv], payout={"USD": 1156.85}), RUN)
    for text in ("Company commission 7%", "\u221291.00", "\u2212101.50", "Fuel balance from USD", "CAD 72.75 = USD 52.15",
                 "Broker # 16481", "Owner-operator \u00b7 Company Commission 7%", "1,156.85"):
        assert text in html


def test_pay_run_page_shows_each_warning_once():
    run = {**RUN, "statements": [{**_st("EMPLOYEE", "HOURLY", []), "id": 1}, {**_st("DRIVER_INC", "CPM", []), "id": 2}]}
    html = render_run_html(run)
    assert html.count("<div>Draft warning</div>") == 1 and "/pay-runs/3/statements/1/view" in html
