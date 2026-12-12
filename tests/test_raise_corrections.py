"""Raise corrections that need no database: pay-period starts and the agreed terms kept in step with the rate."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.services import pay_schedule
from app.services.hiring_terms import HiringTerms
from app.services.person_compensation_setup import CompensationRefused, _require_pay_period_start, _synced_agreed_terms

AGREED = HiringTerms(
    pay_type="payroll", method="mile", driving_kind="long_haul", team="no", licence_class="AZ", probation_days=90,
    currency="CAD", rate_per_mile="0.65", empty_miles="no", province="ON", hire_date="2026-12-22",
    start_date="2026-12-28", frequency="BIWEEKLY", payday=5, hold_weeks=1, overtime="44", vacation_pct="4",
    vacation_method="every_pay", escrow="no", detention_rate="25", stop_pay="50",
).model_dump(mode="json")  # start date: Monday, December 28, 2026


def _values(**kw):
    base = {"gross_calc_type": "CPM", "cpm_loaded": Decimal("0.70"), "cpm_empty": Decimal("0"), "hourly_rate": None,
            "salary_amount": None, "percent_rate": None, "currency": "CAD", "settlement_frequency": "BIWEEKLY"}
    return {**base, **kw}


def test_biweekly_periods_start_on_every_second_monday_from_the_start_date():
    schedule = pay_schedule.Schedule("BIWEEKLY", date(2026, 12, 30), 5, 1)  # the week of Monday, December 28
    assert pay_schedule.starts_a_period(schedule, date(2026, 12, 28))
    assert pay_schedule.starts_a_period(schedule, date(2027, 1, 11))
    assert not pay_schedule.starts_a_period(schedule, date(2027, 1, 4))   # the Monday in between
    assert not pay_schedule.starts_a_period(schedule, date(2027, 4, 15))  # a Thursday
    assert pay_schedule.period_start_on_or_after(schedule, date(2027, 4, 15)) == date(2027, 4, 19)


def test_monthly_periods_are_calendar_months_and_semi_monthly_is_not_checked():
    assert pay_schedule.starts_a_period(pay_schedule.Schedule("MONTHLY", date(2026, 12, 1), None, 1, "15"), date(2027, 2, 1))
    assert not pay_schedule.starts_a_period(pay_schedule.Schedule("MONTHLY", date(2026, 12, 1), None, 1, "15"), date(2027, 2, 2))
    assert pay_schedule.starts_a_period(pay_schedule.Schedule("SEMI_MONTHLY", date(2026, 12, 1), None, 1, "15", "Last day"), date(2027, 2, 9))


def test_a_raise_mid_period_is_refused_with_the_next_period_starts():
    with pytest.raises(CompensationRefused) as refused:
        _require_pay_period_start(AGREED, _values(), date(2027, 4, 15))
    assert "April 19, 2027" in refused.value.detail and "first day of a pay period" in refused.value.detail
    _require_pay_period_start(AGREED, _values(), date(2027, 4, 19))  # a period start: accepted
    _require_pay_period_start({"frequency": "BIWEEKLY"}, _values(), date(2027, 4, 15))  # no known schedule: nothing to check


def test_agreed_terms_follow_the_new_rate_and_keep_what_payroll_reads():
    new = _synced_agreed_terms(AGREED, _values())
    assert new["rate_per_mile"] in ("0.7", "0.70", "0.7000") and AGREED["rate_per_mile"] != new["rate_per_mile"]
    assert new["payday"] == 5 and new["hold_weeks"] == 1 and new["start_date"] == AGREED["start_date"]
    assert new["deductions"] == AGREED["deductions"] and new["escrow"] == "no"
    assert new["detention_rate"] is not None  # still per mile
    assert AGREED["rate_per_mile"] in ("0.65", "0.6500")  # the version it replaces is not touched


def test_changing_to_hourly_drops_per_mile_terms_and_detention():
    new = _synced_agreed_terms(AGREED, _values(gross_calc_type="HOURLY", hourly_rate=Decimal("27.5"), cpm_loaded=None, cpm_empty=None))
    assert new["method"] == "hour" and new["rate_per_mile"] is None and new["detention_rate"] is None and new["stop_pay"] is None
    assert Decimal(new["hourly_rate"]) == Decimal("27.5")


def test_commission_keeps_what_the_company_keeps():
    new = _synced_agreed_terms(AGREED, _values(gross_calc_type="PERCENT_REVENUE", percent_rate=Decimal("0.75"), cpm_loaded=None, cpm_empty=None))
    assert new["method"] == "comm" and Decimal(new["commission_pct"]) == Decimal("25.00")


def test_terms_that_are_not_hiring_terms_are_left_alone():
    assert _synced_agreed_terms({"hold_weeks": 1, "unknown_key": 5}, _values()) == {"hold_weeks": 1, "unknown_key": 5}
    assert _synced_agreed_terms(None, _values()) is None
