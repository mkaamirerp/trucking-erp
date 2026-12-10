"""Driver compensation setup (tenant payees + compensation_profiles) — combined-mode slice."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import GrossCalcType, SettlementFrequency


class PersonCompensationGrossModel(str, Enum):
    """UI-facing subset of GrossCalcType for onboarding card (HYBRID deferred)."""

    CPM = GrossCalcType.CPM.value
    PERCENT_REVENUE = GrossCalcType.PERCENT_REVENUE.value
    FLAT_PER_LOAD = GrossCalcType.FLAT_PER_LOAD.value
    HOURLY = GrossCalcType.HOURLY.value
    SALARY = GrossCalcType.SALARY.value


class PersonCompensationSetupOut(BaseModel):
    payee_id: int | None = None
    worker_type: str | None = Field(
        default=None,
        description="Tenant payees.worker_type; aligned with PersonWorkDetails when present.",
    )
    gross_calc_type: str | None = None
    currency: str | None = None
    percent_rate: Decimal | None = None
    cpm_loaded: Decimal | None = None
    cpm_empty: Decimal | None = None
    hourly_rate: Decimal | None = None
    salary_amount: Decimal | None = None
    flat_amount: Decimal | None = None
    settlement_frequency: str | None = None
    pay_weeks_behind: int | None = None
    participates_in_fuel_discount_program: bool = False
    dispatch_fee_enabled: bool = False
    dispatch_fee_rate: Decimal = Field(default=Decimal("0"))
    dispatch_fee_basis: str = "GROSS"
    employment_relationship_type: str | None = Field(
        default=None,
        description="From person_work_details when row exists (read-only context for UI).",
    )
    effective_from: date | None = Field(
        default=None, description="First day the returned (current) compensation version applies."
    )
    scheduled_change_effective_from: date | None = Field(
        default=None, description="Start date of a saved future compensation version, if any."
    )

    model_config = ConfigDict(from_attributes=True)


class PersonCompensationSetupWrite(BaseModel):
    gross_calc_type: PersonCompensationGrossModel
    #: ISO pay currency. None keeps the current agreement's currency; it is never guessed.
    currency: Literal["CAD", "USD"] | None = None
    # percent_rate is a fraction of revenue: 0.75 means 75%. Values above 1 are rejected, never divided.
    percent_rate: Decimal | None = Field(default=None, decimal_places=4)
    cpm_loaded: Decimal | None = Field(default=None, decimal_places=4)
    cpm_empty: Decimal | None = Field(default=None, ge=Decimal("0"), decimal_places=4)
    hourly_rate: Decimal | None = Field(default=None, decimal_places=4)
    salary_amount: Decimal | None = Field(default=None, decimal_places=2)
    flat_amount: Decimal | None = Field(default=None, decimal_places=2)
    settlement_frequency: SettlementFrequency
    #: How many weeks pay runs behind (Payroll MASTER 3D). None keeps what the current agreement says.
    pay_weeks_behind: int | None = Field(default=None, ge=0, le=2)
    participates_in_fuel_discount_program: bool = False
    dispatch_fee_enabled: bool = False
    dispatch_fee_rate: Decimal = Field(
        default=Decimal("0"), ge=Decimal("0"), le=Decimal("1"), decimal_places=4
    )
    dispatch_fee_basis: str = Field(default="GROSS", max_length=32)
    effective_from: date | None = Field(
        default=None,
        description="First work date the new rates apply (default: today). Past dates are rejected.",
    )

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _rates_match_model(self) -> PersonCompensationSetupWrite:
        g = GrossCalcType(self.gross_calc_type.value)
        if self.percent_rate is not None and not (0 < self.percent_rate <= 1):
            raise ValueError("percent_rate must be a fraction > 0 and <= 1 (0.75 = 75%)")
        if self.cpm_loaded is not None and self.cpm_loaded <= 0:
            raise ValueError("cpm_loaded must be > 0 when provided")
        if g == GrossCalcType.PERCENT_REVENUE:
            if self.percent_rate is None or self.percent_rate <= 0 or self.percent_rate > 1:
                raise ValueError(
                    "percent_rate must be a fraction > 0 and <= 1 for PERCENT_REVENUE (0.75 = 75%)"
                )
        elif g == GrossCalcType.CPM:
            if self.cpm_loaded is None or self.cpm_loaded <= 0:
                raise ValueError("cpm_loaded is required and must be > 0 for CPM")
        elif g == GrossCalcType.HOURLY:
            if self.hourly_rate is None or self.hourly_rate <= 0:
                raise ValueError("hourly_rate is required and must be > 0 for HOURLY")
        elif g == GrossCalcType.SALARY:
            if self.salary_amount is None or self.salary_amount <= 0:
                raise ValueError("salary_amount is required and must be > 0 for SALARY")
        elif g == GrossCalcType.FLAT_PER_LOAD:
            if self.flat_amount is None or self.flat_amount <= 0:
                raise ValueError("flat_amount is required and must be > 0 for FLAT_PER_LOAD")
        return self
