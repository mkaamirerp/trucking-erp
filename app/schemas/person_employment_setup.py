"""Employment type + owner-operator fuel option picked by the hiring approver (Onboarding MASTER §1.9–1.10).

Saved on the application (JSON) until final approval, then written to the Person. Owner instruction 2026-11-20:
the admin picks company driver or owner-operator when the application arrives; Combined: hiring admin; Segmented: HR.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Today's choices (owner 2026-11-20). People MASTER names more (employee, contractor, staffing); they come later.
# driver_inc = Driver incorporated / LLC: drives the company truck, paid per mile to their corporation.
EMPLOYMENT_TYPES = ("employee", "owner_operator", "driver_inc")
#: Applications saved before tl05 keep the old word in their frozen JSON.
_OLD_NAMES = {"company_driver": "employee"}

# The four owner-operator fuel options (Fuel MASTER §3.C); values match fuel_oo_pricing_rules.pricing_mode.
OO_FUEL_PRICING_MODES = ("NO_DISCOUNT", "FULL_PROVIDER_DISCOUNT", "FIXED_DISCOUNT", "PERCENT_OF_PROVIDER_DISCOUNT")


class OoFuelPricingChoice(BaseModel):
    pricing_mode: str
    # FIXED_DISCOUNT: discount per litre/gallon, > 0.
    fixed_discount_per_unit: Decimal | None = Field(default=None, decimal_places=6)
    # PERCENT_OF_PROVIDER_DISCOUNT: fraction of the provider discount, 0 < x <= 1 (0.20 = 20%).
    percent_of_provider_discount: Decimal | None = Field(default=None, decimal_places=6)

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _rules(self) -> "OoFuelPricingChoice":
        mode = (self.pricing_mode or "").strip().upper()
        if mode not in OO_FUEL_PRICING_MODES:
            raise ValueError(f"pricing_mode must be one of {list(OO_FUEL_PRICING_MODES)}")
        self.pricing_mode = mode
        if mode == "FIXED_DISCOUNT":
            if self.fixed_discount_per_unit is None or self.fixed_discount_per_unit <= 0:
                raise ValueError("fixed_discount_per_unit is required and must be > 0 for FIXED_DISCOUNT")
            self.percent_of_provider_discount = None
        elif mode == "PERCENT_OF_PROVIDER_DISCOUNT":
            p = self.percent_of_provider_discount
            if p is None or not (0 < p <= 1):
                raise ValueError("percent_of_provider_discount must be a fraction > 0 and <= 1 (0.20 = 20%)")
            self.fixed_discount_per_unit = None
        else:
            self.fixed_discount_per_unit = None
            self.percent_of_provider_discount = None
        return self


class PersonEmploymentSetup(BaseModel):
    employment_relationship_type: str
    # For an owner-operator who pays fuel; cleared for a company driver.
    oo_fuel_pricing: OoFuelPricingChoice | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _rules(self) -> "PersonEmploymentSetup":
        t = (self.employment_relationship_type or "").strip().lower()
        t = _OLD_NAMES.get(t, t)
        if t not in EMPLOYMENT_TYPES:
            raise ValueError(f"employment_relationship_type must be one of {list(EMPLOYMENT_TYPES)}")
        self.employment_relationship_type = t
        # No fuel option when the company pays the owner-operator's fuel (compensation step).
        if t != "owner_operator":
            self.oo_fuel_pricing = None
        return self
