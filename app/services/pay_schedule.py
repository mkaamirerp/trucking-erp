"""Pay schedule: periods, paydays and recurring-charge timing (Payroll MASTER 3C and 3D). Pure functions, no database.

Work weeks run Monday to Sunday. The payday of a period is the chosen weekday of the period's last week plus the hold
(weeks); a weekend or holiday payday moves to the business day before. Semi-monthly and monthly use the dates chosen.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

PER_YEAR = {"WEEKLY": 52, "BIWEEKLY": 26, "SEMI_MONTHLY": 24, "MONTHLY": 12}
PAYS_PER_MONTH = {"WEEKLY": 4, "BIWEEKLY": 2, "SEMI_MONTHLY": 2, "MONTHLY": 1}


@dataclass(frozen=True)
class Schedule:
    frequency: str                     # WEEKLY | BIWEEKLY | SEMI_MONTHLY | MONTHLY
    start: date                        # first day of work: the first period starts on the Monday of this week
    weekday: int | None = None         # 1 = Monday .. 7 = Sunday (weekly, biweekly)
    hold_weeks: int = 1
    day_first: str | None = None       # semi-monthly and monthly: "1".."31" or "Last day"
    day_second: str | None = None

    def complete(self) -> bool:
        if self.frequency in ("WEEKLY", "BIWEEKLY"):
            return self.weekday in range(1, 8)
        if self.frequency == "SEMI_MONTHLY":
            return bool(self.day_first and self.day_second)
        return self.frequency == "MONTHLY" and bool(self.day_first)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year: int, country: str | None) -> set[date]:
    """Statutory holidays on which no payday falls. Canada (Ontario list); other countries: weekends only."""
    if (country or "").upper() != "CA":
        return set()
    victoria = date(year, 5, 24) - timedelta(days=(date(year, 5, 24).weekday() - 0) % 7)
    return {date(year, 1, 1), _nth_weekday(year, 2, 0, 3), _easter(year) - timedelta(days=2), victoria,
            date(year, 7, 1), _nth_weekday(year, 9, 0, 1), _nth_weekday(year, 10, 0, 2),
            date(year, 12, 25), date(year, 12, 26)}


def business_day_before(d: date, country: str | None) -> date:
    while d.weekday() >= 5 or d in holidays(d.year, country):
        d -= timedelta(days=1)
    return d


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _scheduled_day(year: int, month: int, text: str | None) -> date:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, last if (text or "").lower().startswith("last") else min(int(text), last))


def _month_dates(s: Schedule, year: int, month: int) -> list[date]:
    days = [s.day_first] if s.frequency == "MONTHLY" else [s.day_first, s.day_second]
    return sorted(_scheduled_day(year, month, x) for x in days)


def payday_for_period(s: Schedule, period_end: date, country: str | None) -> date | None:
    """Payday of the period ending on period_end (Payroll MASTER 3D), or None while the schedule is incomplete."""
    if not s.complete():
        return None
    if s.frequency in ("WEEKLY", "BIWEEKLY"):
        sunday = _monday(period_end) + timedelta(days=6)
        return business_day_before(sunday - timedelta(days=7) + timedelta(days=s.weekday + 7 * s.hold_weeks), country)
    target = period_end + timedelta(days=7 * s.hold_weeks)
    year, month = target.year, target.month
    for _ in range(3):
        for d in _month_dates(s, year, month):
            if d >= target:
                return business_day_before(d, country)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return None


def paydays(s: Schedule, first: date, last: date, country: str | None) -> list[date]:
    """Every payday of this schedule from the start date's cycle with first <= payday <= last (adjusted dates)."""
    if not s.complete():
        return []
    out: list[date] = []
    if s.frequency in ("WEEKLY", "BIWEEKLY"):
        length = 7 if s.frequency == "WEEKLY" else 14
        begin = _monday(s.start)
        while True:
            end = begin + timedelta(days=length - 1)
            pay = payday_for_period(s, end, country)
            if pay > last:
                break
            if pay >= first:
                out.append(pay)
            begin += timedelta(days=length)
    else:
        year, month = first.year, first.month
        while date(year, month, 1) <= last:
            for d in _month_dates(s, year, month):
                pay = business_day_before(d, country)
                if first <= pay <= last:
                    out.append(pay)
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return sorted(set(out))


def period_start_on_or_after(s: Schedule, day: date) -> date | None:
    """The first pay-period start on or after ``day``. Weekly and bi-weekly periods are whole Monday-to-Sunday weeks
    counted from the Monday of the start date; monthly periods are calendar months. Semi-monthly has no defined
    periods (only paydays), so None: nothing can be checked."""
    if s.frequency in ("WEEKLY", "BIWEEKLY"):
        length = 7 if s.frequency == "WEEKLY" else 14
        begin = _monday(s.start)
        if day <= begin:
            return begin
        return begin + timedelta(days=-(-(day - begin).days // length) * length)
    if s.frequency == "MONTHLY":
        return day if day.day == 1 else month_range(day.year, day.month)[1] + timedelta(days=1)
    return None


def starts_a_period(s: Schedule, day: date) -> bool:
    """True when ``day`` is the first day of a pay period (or periods are not defined for this frequency)."""
    first = period_start_on_or_after(s, day)
    return first is None or first == day


def month_range(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def yearly_part(amount: Decimal, frequency: str, ordinal: int, count: int) -> Decimal:
    """A yearly premium spread over every pay of the year (3B row 4): equal parts, cents on the last pay."""
    q = Decimal("0.01")
    each = (amount / count).quantize(q)
    return (amount - each * (count - 1)).quantize(q) if ordinal == count - 1 else each
