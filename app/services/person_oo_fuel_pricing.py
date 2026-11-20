"""Owner-operator fuel option of a Person (Fuel MASTER §3.C): chosen at hiring, viewable/editable in People.

Stored in the existing effective-dated ``fuel_oo_pricing_rules`` (keyed by the person's payee). A change closes the
covering rule and starts a new one; nothing is rewritten and the locked application is never touched.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fuel import FuelOwnerOperatorPricingRule
from app.schemas.person_employment_setup import OoFuelPricingChoice
from app.services.fuel_oo_pricing import assert_proposed_oo_pricing_rule_no_overlap


async def oo_fuel_pricing_storage_available(db: AsyncSession) -> bool:
    return bool(await db.scalar(text("SELECT to_regclass('fuel_oo_pricing_rules') IS NOT NULL")))


def _row_map(r: FuelOwnerOperatorPricingRule) -> dict[str, Any]:
    return {
        "owner_operator_payee_id": r.owner_operator_payee_id,
        "effective_from": r.effective_from,
        "effective_to": r.effective_to,
    }


def _same(rule: FuelOwnerOperatorPricingRule, choice: OoFuelPricingChoice) -> bool:
    def eq(a: Decimal | None, b: Decimal | None) -> bool:
        return (a is None and b is None) or (a is not None and b is not None and Decimal(a) == Decimal(b))

    return (
        rule.pricing_mode == choice.pricing_mode
        and eq(rule.fixed_discount_per_unit, choice.fixed_discount_per_unit)
        and eq(rule.percent_of_provider_discount, choice.percent_of_provider_discount)
    )


async def get_current_oo_fuel_pricing(
    db: AsyncSession, *, tenant_id: int, payee_id: int, at: datetime | None = None
) -> tuple[OoFuelPricingChoice, datetime] | None:
    if not await oo_fuel_pricing_storage_available(db):
        return None
    now = at or datetime.now(timezone.utc)
    rows = (
        await db.scalars(
            select(FuelOwnerOperatorPricingRule)
            .where(
                FuelOwnerOperatorPricingRule.tenant_id == tenant_id,
                FuelOwnerOperatorPricingRule.owner_operator_payee_id == payee_id,
            )
            .order_by(FuelOwnerOperatorPricingRule.effective_from.desc(), FuelOwnerOperatorPricingRule.id.desc())
        )
    ).all()
    for r in rows:
        if r.effective_from <= now and (r.effective_to is None or now < r.effective_to):
            return (
                OoFuelPricingChoice(
                    pricing_mode=r.pricing_mode,
                    fixed_discount_per_unit=r.fixed_discount_per_unit,
                    percent_of_provider_discount=r.percent_of_provider_discount,
                ),
                r.effective_from,
            )
    return None


async def set_oo_fuel_pricing(
    db: AsyncSession,
    *,
    tenant_id: int,
    payee_id: int,
    choice: OoFuelPricingChoice,
    actor: str | None = None,
    now: datetime | None = None,
) -> bool:
    """Make ``choice`` the applicable rule from now on. Returns False when it is already the covering rule."""
    if not await oo_fuel_pricing_storage_available(db):
        raise ValueError("oo_fuel_pricing_storage_unavailable")
    now = now or datetime.now(timezone.utc)
    rules = list(
        (
            await db.scalars(
                select(FuelOwnerOperatorPricingRule)
                .where(
                    FuelOwnerOperatorPricingRule.tenant_id == tenant_id,
                    FuelOwnerOperatorPricingRule.owner_operator_payee_id == payee_id,
                )
                .with_for_update()
            )
        ).all()
    )
    if any(r.effective_from > now for r in rules):
        raise ValueError("oo_fuel_pricing_future_rule_exists")
    covering = next((r for r in rules if r.effective_to is None or now < r.effective_to), None)
    if covering is not None and _same(covering, choice):
        return False
    if covering is not None:
        covering.effective_to = now
        await db.flush()
    proposed = {"owner_operator_payee_id": payee_id, "effective_from": now, "effective_to": None}
    assert_proposed_oo_pricing_rule_no_overlap(proposed=proposed, existing_rules=[_row_map(r) for r in rules])
    db.add(
        FuelOwnerOperatorPricingRule(
            tenant_id=tenant_id,
            owner_operator_payee_id=payee_id,
            pricing_mode=choice.pricing_mode,
            fixed_discount_per_unit=choice.fixed_discount_per_unit,
            percent_of_provider_discount=choice.percent_of_provider_discount,
            rule_version="hiring" if covering is None else "people",
            effective_from=now,
            effective_to=None,
            created_by=actor,
        )
    )
    await db.flush()
    return True
