"""Payroll MASTER 3C and 3D examples, checked as written."""
from datetime import date
from decimal import Decimal as D

from app.services import pay_calc, pay_schedule as ps

START = date(2026, 11, 23)  # the MASTER's example: start Monday Nov 23, Friday payday


def _s(freq, hold, weekday=5, start=START, **kw):
    return ps.Schedule(freq, start, weekday, hold, **kw)


def test_master_3d_payday_table():
    for freq, end, expected in (("WEEKLY", date(2026, 11, 29), (date(2026, 11, 27), date(2026, 12, 4), date(2026, 12, 11))),
                                ("BIWEEKLY", date(2026, 12, 6), (date(2026, 12, 4), date(2026, 12, 11), date(2026, 12, 18)))):
        assert tuple(ps.payday_for_period(_s(freq, h), end, "CA") for h in (0, 1, 2)) == expected


def test_holiday_or_weekend_payday_moves_to_the_business_day_before():
    # Biweekly period Dec 7-20: Friday Dec 25 is Christmas -> Thursday Dec 24 (the MASTER's example)
    assert ps.payday_for_period(_s("BIWEEKLY", 1), date(2026, 12, 13), "CA") == date(2026, 12, 18)
    assert ps.payday_for_period(_s("BIWEEKLY", 1), date(2026, 12, 20), "CA") == date(2026, 12, 24)
    assert ps.payday_for_period(_s("WEEKLY", 0, weekday=6), date(2026, 11, 29), "CA") == date(2026, 11, 27)  # Saturday -> Friday
    assert ps.payday_for_period(_s("BIWEEKLY", 1, start=date(2026, 12, 14)), date(2026, 12, 27), "CA") == date(2026, 12, 31)  # Jan 1


def test_semi_monthly_and_monthly_use_the_chosen_dates():
    semi = ps.Schedule("SEMI_MONTHLY", START, None, 0, "1", "16")
    assert ps.payday_for_period(semi, date(2026, 12, 10), "CA") == date(2026, 12, 16)
    monthly = ps.Schedule("MONTHLY", START, None, 0, "Last day")
    assert ps.payday_for_period(monthly, date(2026, 12, 10), "CA") == date(2026, 12, 31)
    assert ps.payday_for_period(ps.Schedule("MONTHLY", START, None, 0, None), date(2026, 12, 10), "CA") is None


def test_biweekly_extra_pay_in_a_month_takes_nothing_and_the_year_is_exact():
    days = ps.paydays(_s("BIWEEKLY", 1), date(2027, 1, 1), date(2027, 12, 31), "CA")
    per_month = {}
    for d in days:
        per_month.setdefault(d.month, []).append(d)
    taken = D(0)
    for month, ds in per_month.items():
        for i in range(len(ds)):
            taken += pay_calc.monthly_part(D("1500"), "BIWEEKLY", i)
    assert max(len(v) for v in per_month.values()) == 3 and taken == D("18000.00")


def test_weekly_fifth_pay_takes_nothing_and_cents_land_on_the_last_part():
    assert [pay_calc.monthly_part(D("1500"), "WEEKLY", i) for i in range(5)] == [D("375.00")] * 4 + [D("0.00")]
    assert [pay_calc.monthly_part(D("1234.57"), "WEEKLY", i) for i in range(4)] == [D("308.64")] * 3 + [D("308.65")]


def test_yearly_insurance_is_spread_over_every_pay_with_cents_on_the_last():
    parts = [ps.yearly_part(D("2400.00"), "BIWEEKLY", i, 26) for i in range(26)]
    assert sum(parts) == D("2400.00") and parts[0] == D("92.31") and parts[-1] == D("92.25")
