"""Pure pay arithmetic for one Person (no database). Rules: docs/payroll_settlements/MASTER.md.

A missing term never gets a default: the line is left out or the statement carries a blocker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

OWNER_OPERATOR = "OWNER_OPERATOR"
EMPLOYEE = "EMPLOYEE"
PUMP_PRICE_MODE = "NO_DISCOUNT"
_CENT = Decimal("0.01")

#: There is no 'eligible' value: nothing here can establish that a statement may be paid.
SETTLEMENT_BLOCKED = "blocked"
SETTLEMENT_NOT_EVALUATED = "not_evaluated"
NO_COMPANY_PAYMENT = (
    "No authoritative record that the company has been paid. A cleared POD alone does not make this eligible."
)


def money(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Terms:
    worker_type: str
    method: str
    cpm_loaded: Decimal | None = None
    cpm_empty: Decimal | None = None
    hourly_rate: Decimal | None = None
    currency: str | None = None


@dataclass(frozen=True)
class Agreement:
    """One compensation version. effective_to is the inclusive last day."""

    id: int
    effective_from: date
    effective_to: date | None

    def covers(self, day: date) -> bool:
        return self.effective_from <= day and (self.effective_to is None or day <= self.effective_to)


def agreement_for_work_dates(agreements: list[Agreement], work: list[tuple[str, date]]) -> Agreement:
    """The one agreement covering every (source, work date). ValueError says why there is none.

    Splitting one statement across agreements is not calculated, so that case is refused.
    """
    used: dict[int, Agreement] = {}
    seen: list[str] = []
    for source, day in sorted(work, key=lambda w: (w[1], w[0])):
        covering = [a for a in agreements if a.covers(day)]
        if not covering:
            raise ValueError(f"no pay agreement covers {source} on {day}")
        agreement = max(covering, key=lambda a: (a.effective_from, a.id))
        if agreement.id not in used:
            used[agreement.id] = agreement
            seen.append(f"{source} on {day} falls under the agreement effective {agreement.effective_from}")
    if not used:
        raise ValueError("no work dates to match to a pay agreement")
    if len(used) > 1:
        raise ValueError(
            "the work crosses pay agreements, which is not calculated yet: " + "; ".join(seen)
            + ". Choose a period that stays within one agreement"
        )
    return next(iter(used.values()))


@dataclass(frozen=True)
class Miles:
    id: int
    trip_number: str
    load_number: str | None
    movement: str
    miles: Decimal
    is_sample: bool
    pod_cleared: bool


@dataclass(frozen=True)
class Hours:
    id: int
    trip_number: str | None
    started_at: datetime
    ended_at: datetime
    is_sample: bool


@dataclass(frozen=True)
class Charge:
    id: int
    description: str
    amount: Decimal
    currency: str | None
    #: Fuel only: the owner-operator's fuel option on the transaction date.
    pricing_mode: str | None = None


@dataclass(frozen=True)
class Line:
    kind: str
    source_module: str
    source_id: int
    description: str
    quantity: Decimal | None
    rate: Decimal | None
    amount: Decimal
    currency: str | None
    is_sample: bool | None


@dataclass
class Result:
    settlement_status: str
    settlement_reason: str
    lines: list[Line] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)


#: BVD product codes for fuel (tractor, trailer, DEF). Scale, cash, oil and the rest are not fuel.
BVD_FUEL_CODES = ("TA", "TF", "DF")


def is_fuel_product(vendor: str | None, product: str | None) -> bool:
    name = (product or "").strip().upper()
    if (vendor or "").upper() == "BVD":
        return name in BVD_FUEL_CODES
    return "DIESEL" in name or "DEF" in name


def pump_amount(total: Decimal, retail: Decimal | None, quantity: Decimal | None) -> tuple[Decimal, str]:
    """Pump price is retail x quantity. A source with no retail price (manual entry) has only its total."""
    if retail is None or quantity is None:
        return money(total), "pump price"
    return money(retail * quantity), f"pump price {retail:.4f} x {quantity:.2f}"


def build_statement(
    terms: Terms,
    *,
    trip_numbers: list[str],
    miles: list[Miles],
    hours: list[Hours],
    fuel: list[Charge],
    tolls: list[Charge],
) -> Result:
    owner_operator = terms.worker_type == OWNER_OPERATOR
    if owner_operator:
        # No input can lift this: Billing does not record the company being paid.
        out = Result(SETTLEMENT_BLOCKED, NO_COMPANY_PAYMENT)
    elif terms.worker_type == EMPLOYEE:
        out = Result(SETTLEMENT_NOT_EVALUATED, "Settlement eligibility is not evaluated for a draft.")
    else:
        out = Result(SETTLEMENT_BLOCKED, f"No eligibility rule is built for {terms.worker_type}.")

    if terms.method == "CPM":
        for trip in trip_numbers:
            if not any(m.trip_number == trip for m in miles):
                out.blockers.append(f"No miles recorded for completed Trip {trip}.")
        for m in miles:
            rate = terms.cpm_loaded if m.movement == "loaded" else terms.cpm_empty
            label = f"{m.trip_number} {m.movement} miles" + (f", Load {m.load_number}" if m.load_number else "")
            if rate is None:
                out.blockers.append(f"No {m.movement} mileage rate on the agreement; {label} not paid.")
            elif owner_operator and m.load_number and not m.pod_cleared:
                out.blockers.append(f"POD not cleared for Load {m.load_number}; {label} held back.")
            else:
                out.lines.append(
                    Line("earning", "trip_miles", m.id, label, m.miles, rate, money(m.miles * rate), terms.currency, m.is_sample)
                )
    elif terms.method == "HOURLY":
        for trip in trip_numbers:
            if not any(h.trip_number == trip for h in hours):
                out.blockers.append(f"No work hours recorded for completed Trip {trip}.")
        total = Decimal("0")
        for h in hours:
            worked = money(Decimal(int((h.ended_at - h.started_at).total_seconds())) / Decimal(3600))
            total += worked
            label = f"Hours {h.trip_number or ''} {h.started_at:%Y-%m-%d %H:%M} to {h.ended_at:%H:%M} UTC".replace("  ", " ")
            if terms.hourly_rate is None:
                out.blockers.append(f"No hourly rate on the agreement; {label} not paid.")
            else:
                out.lines.append(
                    Line("earning", "work_hours", h.id, label, worked, terms.hourly_rate,
                         money(worked * terms.hourly_rate), terms.currency, h.is_sample)
                )
        if total > 40:
            out.blockers.append(f"{total} hours in the period: overtime is not calculated.")
    else:
        out.blockers.append(f"Pay method {terms.method} is not calculated yet; no earnings.")

    if owner_operator:
        for f in fuel:
            if f.pricing_mode != PUMP_PRICE_MODE:
                out.blockers.append(
                    f"{f.description}: fuel option {f.pricing_mode or 'not recorded'} is not calculated; not deducted."
                )
            else:
                out.lines.append(
                    Line("deduction", "fuel_transaction", f.id, f.description, None, None,
                         money(f.amount), f.currency, None)
                )
        for t in tolls:
            out.blockers.append(f"{t.description} {t.currency or 'currency not recorded'} {money(t.amount)}: who pays tolls was not recorded at hiring; not deducted.")
    elif terms.worker_type == EMPLOYEE:
        out.blockers.append("Employee source deductions (CPP, EI, tax) and vacation pay are not calculated.")

    if terms.currency is None:
        out.blockers.append("Pay currency is not recorded on the agreement.")
    out.blockers.append("Rates are not recorded as owner-confirmed. Draft only, not for payment.")
    return out


def totals_by_currency(lines: list[tuple[str, str | None, Decimal]]) -> list[dict]:
    """(kind, currency, amount) -> totals per currency. Currencies are never netted against each other."""
    sums: dict[str | None, dict[str, Decimal]] = {}
    for kind, currency, amount in lines:
        row = sums.setdefault(currency, {"earnings": Decimal("0.00"), "deductions": Decimal("0.00")})
        row["earnings" if kind == "earning" else "deductions"] += amount
    return [{"currency": c, **v} for c, v in sorted(sums.items(), key=lambda kv: kv[0] or "")]
