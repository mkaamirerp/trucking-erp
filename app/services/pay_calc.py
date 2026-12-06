"""Pure pay arithmetic for one Person (no database). Rules: docs/payroll_settlements/MASTER.md.

A missing term never gets a default: the line is left out or the statement carries a blocker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

OWNER_OPERATOR = "OWNER_OPERATOR"
EMPLOYEE = "EMPLOYEE"
DRIVER_INC = "DRIVER_INC"
PUMP_PRICE_MODE = "NO_DISCOUNT"
_CENT = Decimal("0.01")

#: There is no 'eligible' value: nothing here can establish that a statement may be paid.
SETTLEMENT_BLOCKED = "blocked"
SETTLEMENT_NOT_EVALUATED = "not_evaluated"
NO_COMPANY_PAYMENT = (
    "No authoritative record that the company has been paid. A cleared POD alone does not make this eligible."
)


#: Company currency is the currency of the company's country (owner 2026-12-06, Payroll MASTER 3H). No other default.
_COUNTRY_CURRENCY = {"CA": "CAD", "US": "USD"}


def company_currency(country_code: str | None) -> str | None:
    return _COUNTRY_CURRENCY.get((country_code or "").strip().upper())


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
    #: Company Commission: the share PAID to the owner-operator (the agreement stores it so; the company keeps the rest).
    percent_paid: Decimal | None = None
    #: Who pays tolls, from the agreement: "oo", "company" or None when not recorded.
    tolls_payer: str | None = None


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
    pod_cleared: bool


@dataclass(frozen=True)
class Hours:
    id: int
    trip_number: str | None
    started_at: datetime
    ended_at: datetime


@dataclass(frozen=True)
class CommissionLoad:
    """A delivered Load, paid on its customer rate in the Load's own currency (Payroll MASTER 3B, 3H)."""

    id: int
    load_number: str
    broker_ref: str | None
    currency: str | None
    customer_rate: Decimal | None
    pod_cleared: bool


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
    commission_loads: list[CommissionLoad] | None = None,
    recurring: list["Line"] | None = None,
    bank_rate: Decimal | None = None,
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
                    Line("earning", "trip_miles", m.id, label, m.miles, rate, money(m.miles * rate), terms.currency)
                )
    elif terms.method == "PERCENT_REVENUE":
        if not owner_operator:
            out.blockers.append("Company Commission is calculated for owner-operators only.")
        elif terms.percent_paid is None:
            out.blockers.append("No commission percentage on the agreement; no Load paid.")
        else:
            kept_pct = ((Decimal("1") - terms.percent_paid) * 100).normalize()
            for ld in commission_loads or []:
                label = f"Load {ld.load_number}" + (f" broker # {ld.broker_ref}" if ld.broker_ref else "")
                if ld.customer_rate is None or ld.currency is None:
                    out.blockers.append(f"{label}: no customer rate or no currency on the Load; not paid.")
                elif not ld.pod_cleared:
                    out.blockers.append(f"POD not cleared for {label}; held back.")
                else:
                    net = money(ld.customer_rate * terms.percent_paid)
                    out.lines.append(Line(
                        "earning", "load_commission", ld.id,
                        f"{label}: gross {ld.currency} {money(ld.customer_rate)} less company commission {kept_pct:f}% "
                        f"({money(ld.customer_rate) - net})",
                        money(ld.customer_rate), terms.percent_paid, net, ld.currency))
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
                         money(worked * terms.hourly_rate), terms.currency)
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
                         money(f.amount), f.currency)
                )
        for t in tolls:
            if terms.tolls_payer == "oo":
                out.lines.append(Line("deduction", "toll_transaction", t.id, t.description, None, None, money(t.amount), t.currency))
            elif terms.tolls_payer is None:
                out.blockers.append(f"{t.description} {t.currency or 'currency not recorded'} {money(t.amount)}: who pays tolls was not recorded at hiring; not deducted.")
            # payer "company": a company expense, no deduction and nothing to report
        out.lines.extend(recurring or [])
    elif terms.worker_type == DRIVER_INC:
        # Everything on a Driver Inc. statement is in the company currency (owner 2026-12-06). A charge in another
        # currency is converted here, at the rate typed on the pay run, and shown in both currencies.
        for f in fuel:
            if f.pricing_mode != PUMP_PRICE_MODE:
                out.blockers.append(f"{f.description}: fuel option {f.pricing_mode or 'not recorded'} is not calculated; not deducted.")
            else:
                _convert_charge(out, terms, "fuel_transaction", f, bank_rate)
        for t in tolls:
            if terms.tolls_payer == "oo":  # the Person pays tolls under the agreement
                _convert_charge(out, terms, "toll_transaction", t, bank_rate)
            elif terms.tolls_payer is None:
                out.blockers.append(f"{t.description} {t.currency or 'currency not recorded'} {money(t.amount)}: who pays tolls was not recorded; not deducted.")
        out.lines.extend(recurring or [])
    elif terms.worker_type == EMPLOYEE:
        # Company drivers carry no fuel, toll or ELD deduction (owner 2026-12-06).
        out.blockers.append("Employee source deductions (CPP, EI, tax) and vacation pay are not calculated.")

    if terms.currency is None:
        out.blockers.append("Company currency is not known (company country is not CA or US).")
    out.blockers.append("Rates are not recorded as owner-confirmed. Draft only, not for payment.")
    return out


def convert(amount: Decimal, source: str | None, target: str | None, usd_cad_rate: Decimal | None) -> Decimal | None:
    """Amount in the target currency, or None when it cannot be converted (no rate typed, or not a CAD/USD pair)."""
    if source is None or target is None:
        return None
    if source == target:
        return money(amount)
    if usd_cad_rate is None or usd_cad_rate <= 0:
        return None
    if (source, target) == ("USD", "CAD"):
        return money(amount * usd_cad_rate)
    if (source, target) == ("CAD", "USD"):
        return money(amount / usd_cad_rate)
    return None


def _convert_charge(out: "Result", terms: "Terms", module: str, charge: "Charge", bank_rate: Decimal | None) -> None:
    converted = convert(charge.amount, charge.currency, terms.currency, bank_rate)
    if converted is None:
        out.blockers.append(
            f"{charge.description} {charge.currency or 'currency not recorded'} {money(charge.amount)}: "
            f"cannot be converted to {terms.currency or 'the company currency'} (no bank rate typed on the pay run); not deducted.")
        return
    shown = charge.description if charge.currency == terms.currency else \
        f"{charge.description} {charge.currency} {money(charge.amount)} = {terms.currency} {converted}"
    out.lines.append(Line("deduction", module, charge.id, shown, None, None, converted, terms.currency))


def totals_by_currency(lines: list[tuple[str, str | None, Decimal]]) -> list[dict]:
    """(kind, currency, amount) -> totals per currency. Currencies are never netted against each other."""
    sums: dict[str | None, dict[str, Decimal]] = {}
    for kind, currency, amount in lines:
        row = sums.setdefault(currency, {"earnings": Decimal("0.00"), "deductions": Decimal("0.00")})
        row["earnings" if kind == "earning" else "deductions"] += amount
    return [{"currency": c, **v} for c, v in sorted(sums.items(), key=lambda kv: kv[0] or "")]


#: Standard number of pays in a month by the Person's pay frequency (Payroll MASTER 3C).
PAYS_PER_MONTH = {"WEEKLY": 4, "BIWEEKLY": 2, "SEMI_MONTHLY": 2, "MONTHLY": 1}


def monthly_part(amount: Decimal, frequency: str, ordinal: int) -> Decimal:
    """The part of a monthly charge taken on the pay with this 0-based ordinal in its month (3C rule 2).

    Equal parts rounded to the cent; the remainder goes on the last part. Pays beyond the standard count take nothing.
    """
    parts = PAYS_PER_MONTH[frequency]
    if ordinal >= parts:
        return Decimal("0.00")
    each = money(amount / parts)
    return money(amount - each * (parts - 1)) if ordinal == parts - 1 else each


def settle(lines: list[tuple[str, str | None, Decimal]], usd_cad_rate: Decimal | None) -> dict:
    """Payout by currency (Payroll MASTER 3H, owner-operator settlement).

    Each charge is taken from earnings of its own currency first. Only a shortfall is converted, from the other
    currency's positive balance, at the typed bank rate (CAD per 1 USD). Two positive balances are two payments.
    A shortfall that cannot be covered stays in its own currency. The rate is never shown as a statement line.
    """
    bal: dict[str, Decimal] = {}
    for kind, cur, amount in lines:
        bal[cur or "none"] = bal.get(cur or "none", Decimal("0")) + (amount if kind == "earning" else -amount)
    conversions: list[dict] = []
    if usd_cad_rate is not None and usd_cad_rate > 0 and "CAD" in bal and "USD" in bal:
        for short, other in (("CAD", "USD"), ("USD", "CAD")):
            if bal[short] < 0 < bal[other]:
                need = -bal[short]
                to_short = lambda x: money(x * usd_cad_rate) if other == "USD" else money(x / usd_cad_rate)
                to_other = lambda x: money(x / usd_cad_rate) if other == "USD" else money(x * usd_cad_rate)
                take_other = to_other(need)
                if take_other <= bal[other]:
                    covered = need
                else:
                    take_other = bal[other]
                    covered = min(need, to_short(take_other))
                bal[other] = money(bal[other] - take_other)
                bal[short] = money(bal[short] + covered)
                conversions.append({"from": other, "to": short, "from_amount": take_other, "to_amount": covered})
    return {
        "payout": {c: money(v) for c, v in bal.items() if v > 0},
        "shortfall": {c: money(-v) for c, v in bal.items() if v < 0},
        "conversions": conversions,
    }
