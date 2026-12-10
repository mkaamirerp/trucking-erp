"""Pay periods shown to a Person from the first week (owner 2026-12-10). Pure functions."""
from datetime import date

from app.services.pay_upcoming import period_bounds, periods_from_start, status_of


def test_first_week_shows_even_before_the_start_date():
    assert periods_from_start("WEEKLY", date(2026, 12, 21), date(2026, 12, 10)) == [(date(2026, 12, 21), date(2026, 12, 27))]


def test_weekly_periods_from_the_week_of_the_start_date():
    got = periods_from_start("WEEKLY", date(2026, 12, 4), date(2026, 12, 16))
    assert got == [(date(2026, 11, 30), date(2026, 12, 6)), (date(2026, 12, 7), date(2026, 12, 13)),
                   (date(2026, 12, 14), date(2026, 12, 20))]


def test_biweekly_semi_monthly_and_monthly_bounds():
    assert period_bounds("BIWEEKLY", date(2026, 12, 21), date(2026, 12, 7)) == (date(2026, 12, 21), date(2027, 1, 3))
    assert period_bounds("SEMI_MONTHLY", date(2027, 3, 20), date(2027, 3, 1)) == (date(2027, 3, 16), date(2027, 3, 31))
    assert period_bounds("MONTHLY", date(2027, 2, 10), date(2027, 1, 1)) == (date(2027, 2, 1), date(2027, 2, 28))


def test_status_is_never_paid_or_held():
    start, end, pay = date(2026, 12, 7), date(2026, 12, 13), date(2026, 12, 18)
    assert status_of(start, end, pay, date(2026, 12, 1)) == "not_started"
    assert status_of(start, end, pay, date(2026, 12, 10)) == "in_progress"
    assert status_of(start, end, pay, date(2026, 12, 15)) == "upcoming"
    assert status_of(start, end, pay, date(2026, 12, 21)) == "pay_date_passed"
