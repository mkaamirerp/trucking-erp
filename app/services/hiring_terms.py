"""Hiring stages and the compensation step (mockup docs/application_onboarding/compensation_mockup.html).

The step is saved on the application (``intake_payload.setup_terms``); every field may be blank (Save never blocks).
When nothing required is missing, the existing ``setup_employment`` / ``setup_compensation`` records are written
from it, so the existing approval transaction applies them unchanged.

Owner answers 2026-12-05 (instruction hiring-stages-and-compensation-screen): no offer page or signature yet
(stages 4-6 inactive); no Driver Setup card; no company payday
setting, expense-line list or legal-minimum refusal; pay terms take effect on the start date.
"""
from __future__ import annotations

import re

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.models.person_application import PersonApplication
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.schemas.person_employment_setup import OoFuelPricingChoice, PersonEmploymentSetup
from app.schemas.person_work_details import PersonWorkDetailsWrite
from app.services.person_application_setup import (
    SETUP_COMPENSATION_KEY,
    SETUP_EMPLOYMENT_KEY,
    SETUP_WORK_DETAILS_KEY,
    read_setup_json,
    write_setup_json,
)

SETUP_TERMS_KEY = "setup_terms"
APPLICANT_PICK_KEY = "driver_pay_type"
EVENT_RECOMMENDED = "application_recommended"
EVENT_APPLICATION_APPROVED = "application_approved_draft"

DEDUCTION_KEYS = ("park", "insurance", "plates", "eld", "ifta", "tolls", "fuel")
_NAMES = {"park": "Yard parking", "insurance": "Insurance", "plates": "Plates", "eld": "ELD", "ifta": "IFTA",
          "tolls": "Tolls", "fuel": "Fuel"}
_FUEL_MODES = {"retail": "NO_DISCOUNT", "full": "FULL_PROVIDER_DISCOUNT", "fixed": "FIXED_DISCOUNT",
               "pct": "PERCENT_OF_PROVIDER_DISCOUNT"}
_Money = Decimal | None
_Per = Literal["per month", "per quarter", "per year"] | None


_GROUPED_NUMBER = re.compile(r"\d{1,3}(,\d{3})+(\.\d+)?")


def _without_thousands_commas(value: object) -> object:
    """"1,500" and "60,000" are how people type amounts."""
    if isinstance(value, str) and _GROUPED_NUMBER.fullmatch(value.strip()):
        return value.strip().replace(",", "")
    return value


class DeductionLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    _commas = field_validator("*", mode="before")(_without_thousands_commas)
    key: Literal["park", "insurance", "plates", "eld", "ifta", "tolls", "fuel"]
    payer: Literal["company", "oo"] | None = None
    amount: _Money = Field(default=None, gt=0)
    per: _Per = None
    due_date: date | None = None
    due_day: int | None = Field(default=None, ge=1, le=31)
    mode: Literal["once", "split"] | None = None


class HiringTerms(BaseModel):
    model_config = ConfigDict(extra="forbid")
    _commas = field_validator("*", mode="before")(_without_thousands_commas)
    pay_type: Literal["payroll", "inc", "oo"] | None = None
    method: Literal["mile", "hour", "salary", "comm"] | None = None
    # Driver Inc.: taken from the application; the hiring admin fills them when the application lacks them.
    corporation_legal_name: str | None = Field(default=None, max_length=200)
    business_number: str | None = Field(default=None, max_length=30)
    hst_number: str | None = Field(default=None, max_length=30)
    driving_kind: Literal["long_haul", "city_local", "shunt_yard"] | None = None
    licence_class: str | None = Field(default=None, max_length=20)  # printed in the agreement
    probation_days: Literal[30, 60, 90] | None = None
    team: Literal["no", "primary", "co_driver"] | None = None

    @model_validator(mode="after")
    def _only_long_haul_has_teams(self):
        if self.driving_kind in ("city_local", "shunt_yard"):
            self.team = "no"
        return self

    @model_validator(mode="after")
    def _only_mile_has_detention_and_stop_pay(self):
        # Owner 2026-12-12: hourly is paid for waiting, salary has overtime, commission has its own terms.
        if self.method != "mile":
            self.detention_rate = None
            self.stop_pay = None
        return self

    own_trailer: Literal["no", "yes"] | None = None  # owner-operator only; his truck is given by the type
    currency: Literal["CAD", "USD"] | None = None
    rate_per_mile: _Money = Field(default=None, gt=0, decimal_places=4)
    empty_miles: Literal["paid", "no"] | None = None
    empty_rate: _Money = Field(default=None, gt=0, decimal_places=4)
    hourly_rate: _Money = Field(default=None, gt=0, decimal_places=4)
    salary: _Money = Field(default=None, gt=0, decimal_places=2)
    commission_pct: _Money = Field(default=None, gt=0, lt=100, decimal_places=2)
    detention_rate: _Money = Field(default=None, ge=0)
    stop_pay: _Money = Field(default=None, ge=0)
    hire_date: date | None = None
    start_date: date | None = None
    frequency: Literal["WEEKLY", "BIWEEKLY", "SEMI_MONTHLY", "MONTHLY"] | None = None
    payday: int | None = Field(default=None, ge=1, le=7)
    payday_first: str | None = Field(default=None, max_length=8)
    payday_second: str | None = Field(default=None, max_length=8)
    hold_weeks: int = Field(default=1, ge=0, le=2)
    overtime: Literal["none", "40", "44", "50", "60"] | None = None
    province: str | None = Field(default=None, max_length=40)
    vacation_pct: _Money = Field(default=None, ge=0, le=100)
    vacation_weeks: _Money = Field(default=None, ge=0)
    vacation_method: Literal["accrue", "every_pay"] | None = None
    cpp: Literal["deduct", "exempt"] = "deduct"
    ei: Literal["deduct", "exempt"] = "deduct"
    escrow: Literal["no", "yes"] | None = None
    escrow_total: _Money = Field(default=None, gt=0)
    escrow_amount: _Money = Field(default=None, gt=0)
    escrow_per: _Per = None
    deductions: list[DeductionLine] = Field(default_factory=list, max_length=len(DEDUCTION_KEYS))
    fuel_option: Literal["retail", "full", "fixed", "pct"] | None = None
    fuel_value: _Money = Field(default=None, gt=0)
    fuel_unit: Literal["litre", "gallon"] | None = None


def is_driver(app: PersonApplication) -> bool:
    return str(app.requested_role_code or "").strip().upper() == "DRIVER"


def pay_setup(app: PersonApplication, terms: HiringTerms) -> str | None:
    """"emp" (every other role, and Company driver), "inc" or "oo"; None while a driver type is not picked."""
    if not is_driver(app):
        return "emp"
    return {"payroll": "emp", "inc": "inc", "oo": "oo", None: None}[terms.pay_type]


def allowed_methods(app: PersonApplication, setup: str | None) -> tuple[str, ...]:
    if setup == "emp":
        return ("mile", "hour") if is_driver(app) else ("hour", "salary")
    return {"inc": ("mile",), "oo": ("mile", "comm")}.get(setup or "", ())


CORPORATION_KEYS = ("corporation_legal_name", "business_number", "hst_number")


def corporation(app: PersonApplication, terms: HiringTerms) -> dict[str, str | None]:
    intake = app.intake_payload or {}
    return {k: (getattr(terms, k) or str(intake.get(k) or "")).strip() or None for k in CORPORATION_KEYS}


def read_terms(app: PersonApplication) -> HiringTerms:
    """The saved step; before the first save, the applicant's own pick is preselected."""
    raw = read_setup_json(app, SETUP_TERMS_KEY)
    if raw:
        try:
            return HiringTerms(**raw)
        except ValidationError:
            pass
    intake = app.intake_payload or {}
    pick = intake.get(APPLICANT_PICK_KEY)
    terms = HiringTerms(pay_type=pick if pick in ("payroll", "inc", "oo") and is_driver(app) else None)
    # Trailer contribution is asked once, on the Owner-Operator application; the hiring step only prefills it.
    supplies = str(intake.get("equipment_supplies_trailer") or "").strip().lower()
    if terms.pay_type == "oo" and supplies in ("yes", "no"):
        terms.own_trailer = supplies
    return terms


def stage(app: PersonApplication) -> int:
    """1 received · 2 screening completed · 3 application approved · 4 offer prepared · 7 hired."""
    if str(app.status) == "APPROVED":
        return 7
    events = [e.get("event") for e in (getattr(app, "intake_review_audit", None) or []) if isinstance(e, dict)]
    if "reopened_after_rejection" in events:
        events = events[len(events) - events[::-1].index("reopened_after_rejection"):]
    if EVENT_APPLICATION_APPROVED in events:
        return 4 if read_setup_json(app, SETUP_TERMS_KEY) else 3
    return 2 if EVENT_RECOMMENDED in events or "screening_approved" in events else 1


def missing(app: PersonApplication, terms: HiringTerms, today: date) -> list[tuple[str, str]]:
    """What still refuses the final approval, as (field, message)."""
    out: list[tuple[str, str]] = []

    def need(ok: object, field: str, message: str) -> None:
        if not ok:
            out.append((field, message))

    setup = pay_setup(app, terms)
    if setup is None:
        return [("pay_type", "Choose the pay type.")]
    if setup == "inc":
        corp = corporation(app, terms)
        need(corp["corporation_legal_name"], "corporation_legal_name", "Enter the corporation's legal name.")
        need(corp["business_number"], "business_number", "Enter the corporation's business number.")
    if setup == "oo":
        corp = corporation(app, terms)
        need(corp["corporation_legal_name"], "corporation_legal_name", "Enter the owner-operator's company legal name.")
    if is_driver(app):
        need(terms.driving_kind, "driving_kind", "Choose the kind of driving.")
        need(terms.team, "team", "Choose single or team driver.")
        need(setup != "oo" or terms.own_trailer, "own_trailer", "Say whether the owner-operator brings a trailer.")
    need(terms.method in allowed_methods(app, setup), "method", "Choose how the person is paid.")
    need(terms.currency, "currency", "Choose the pay currency.")
    if terms.method == "mile":
        need(terms.rate_per_mile, "rate_per_mile", "Enter the rate per mile.")
        need(terms.empty_miles, "empty_miles", "Choose whether empty miles are paid.")
        need(terms.empty_miles != "paid" or terms.empty_rate, "empty_rate", "Enter the empty mile rate.")
    need(terms.method != "hour" or terms.hourly_rate, "hourly_rate", "Enter the rate per hour.")
    need(terms.method != "salary" or terms.salary, "salary", "Enter the yearly salary.")
    need(terms.method != "comm" or terms.commission_pct, "commission_pct", "Enter the company commission.")
    need(terms.hire_date, "hire_date", "Enter the hire date.")
    need(terms.start_date, "start_date", "Enter the start date.")
    need(not terms.start_date or terms.start_date >= today, "start_date", "The start date has passed.")
    need(terms.frequency, "frequency", "Choose the pay frequency.")
    if terms.frequency in ("WEEKLY", "BIWEEKLY"):  # picked per person
        need(terms.payday, "payday", "Pick the payday.")
    if terms.frequency == "SEMI_MONTHLY":
        need(terms.payday_first and terms.payday_second, "payday_first", "Choose both pay dates.")
    if terms.frequency == "MONTHLY":
        need(terms.payday_first, "payday_first", "Choose the pay date.")
    if is_driver(app):
        need(terms.escrow, "escrow", "Choose No escrow or Escrow.")
        if terms.escrow == "yes":
            need(terms.escrow_total and terms.escrow_amount and terms.escrow_per, "escrow",
                 "Enter the escrow total, amount and period.")
    if setup == "oo":
        lines = {line.key: line for line in terms.deductions}
        for key in DEDUCTION_KEYS:
            line = lines.get(key)
            if line is None or line.payer is None:
                out.append((key, f"{_NAMES[key]}: choose who pays."))
                continue
            if line.payer != "oo":
                continue
            if key in ("park", "eld"):
                need(line.amount and line.per, key, f"{_NAMES[key]}: enter the amount and period.")
                need(line.per == "per month" or line.due_date, key, f"{_NAMES[key]}: enter the due date.")
            if key == "insurance":
                need(line.amount and line.per in ("per month", "per year"), key,
                     "Insurance: enter the amount and period.")
                need(line.due_day if line.per == "per month" else line.due_date, key, "Insurance: enter the due date.")
            if key == "fuel":
                need(terms.fuel_option, key, "Fuel: choose the fuel discount.")
                need(terms.fuel_option not in ("fixed", "pct") or terms.fuel_value, key,
                     "Fuel: enter the discount.")
                need(terms.fuel_option != "pct" or (terms.fuel_value or 0) <= 100, key, "Fuel: at most 100%.")
    return out


def _fuel_choice(terms: HiringTerms) -> OoFuelPricingChoice | None:
    fuel = next((line for line in terms.deductions if line.key == "fuel"), None)
    if fuel is None or fuel.payer != "oo" or terms.fuel_option is None:
        return None
    mode = _FUEL_MODES[terms.fuel_option]
    return OoFuelPricingChoice(
        pricing_mode=mode,
        fixed_discount_per_unit=terms.fuel_value if mode == "FIXED_DISCOUNT" else None,
        percent_of_provider_discount=(terms.fuel_value or 0) / 100 if mode == "PERCENT_OF_PROVIDER_DISCOUNT" else None,
    )


def _work_details(terms: HiringTerms, kind: str) -> dict:
    own_truck = kind == "owner_operator"  # People MASTER §1A item 2: only this type has its own truck
    own_trailer = own_truck and terms.own_trailer == "yes"
    equipment = ("driver_truck_and_trailer" if own_trailer else "driver_truck_only") if own_truck else "company_equipment"
    return PersonWorkDetailsWrite(
        employment_relationship_type=kind, driver_operating_subtype=terms.driving_kind,
        is_team_driver=terms.team != "no", team_role_type=None if terms.team == "no" else terms.team,
        provides_own_truck=own_truck, provides_own_trailer=own_trailer, equipment_contribution_type=equipment,
    ).model_dump(mode="json")


def save_terms(app: PersonApplication, terms: HiringTerms, today: date, *, signed: bool = False) -> None:
    """Save the step and derive the setup rows from it. ``signed``: the terms are a signed agreement's snapshot and are
    written exactly as signed (no merge from the application, no completeness skip)."""
    if not signed:
        terms = terms.model_copy(update=corporation(app, terms))
    write_setup_json(app, SETUP_TERMS_KEY, terms.model_dump(mode="json"))
    intake = dict(app.intake_payload or {})
    intake.pop(SETUP_EMPLOYMENT_KEY, None)
    intake.pop(SETUP_COMPENSATION_KEY, None)
    intake.pop(SETUP_WORK_DETAILS_KEY, None)
    app.intake_payload = intake
    if not signed and missing(app, terms, today):
        return
    setup = pay_setup(app, terms)
    employment = PersonEmploymentSetup(
        employment_relationship_type={"oo": "owner_operator", "inc": "driver_inc", "emp": "employee"}[setup],
        oo_fuel_pricing=_fuel_choice(terms) if setup == "oo" else None,
    )
    method = {"mile": "CPM", "hour": "HOURLY", "salary": "SALARY", "comm": "PERCENT_REVENUE"}[terms.method]
    rates: dict = {}
    if method == "CPM":
        rates = {"cpm_loaded": terms.rate_per_mile,
                 "cpm_empty": terms.empty_rate if terms.empty_miles == "paid" else Decimal("0")}
    elif method == "HOURLY":
        rates = {"hourly_rate": terms.hourly_rate}
    elif method == "SALARY":
        rates = {"salary_amount": terms.salary}
    else:  # stored value is the share paid; the screen asks what the company keeps
        rates = {"percent_rate": ((Decimal("100") - terms.commission_pct) / 100).quantize(Decimal("0.0001"))}
    compensation = PersonCompensationSetupWrite(
        gross_calc_type=method, currency=terms.currency, settlement_frequency=terms.frequency, effective_from=terms.start_date, **rates)
    write_setup_json(app, SETUP_EMPLOYMENT_KEY, employment.model_dump(mode="json"))
    if is_driver(app):
        write_setup_json(app, SETUP_WORK_DETAILS_KEY, _work_details(terms, employment.employment_relationship_type))
    write_setup_json(app, SETUP_COMPENSATION_KEY, compensation.model_dump(mode="json", exclude_none=True))
