"""Trip miles and hours, POD review, draft pay runs. Tenant admin only until Payroll permissions are designed."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import Annotated

from app.dependencies.authz import require_tenant_admin
from app.core.database import get_db
from app.deps.auth import CurrentUser, get_current_user
from app.deps.load_audit_actor import load_audit_actor
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.pay import TripMiles, WorkHours
from app.models.platform import PlatformTenant
from app.services import pay_runs as service
from app.services import pay_charges, pay_upcoming
from app.services.pay_statement_view import render_run_html, render_statement_html

router = APIRouter(tags=["pay"], dependencies=[Depends(require_tenant_admin)])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MilesBody(_Body):
    load_id: int | None = None
    movement: Literal["loaded", "empty"]
    miles: Decimal = Field(gt=0, le=10000, max_digits=7, decimal_places=1)
    origin: Text
    destination: Text
    provenance: Text


class HoursBody(_Body):
    started_at: AwareDatetime
    ended_at: AwareDatetime
    provenance: Text


class PodReviewBody(_Body):
    decision: Literal["cleared", "rejected"]
    note: str | None = Field(default=None, max_length=500)


class PayRunBody(_Body):
    period_start: date
    period_end: date
    bank_rate_usd_cad: Decimal | None = Field(default=None, gt=0, le=10, max_digits=10, decimal_places=6)


def _actor(user: CurrentUser) -> dict:
    """Audit identity for the central audit writer (same helper the Load routes use)."""
    actor, label = load_audit_actor(user)
    return {"actor": actor, "actor_label": label}


@router.get("/trips/{trip_id}/work")
async def get_trip_work(trip_id: int, tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    return await service.trip_work(db, tenant_id, trip_id)


@router.post("/trips/{trip_id}/miles", status_code=status.HTTP_201_CREATED)
async def post_miles(trip_id: int, body: MilesBody, tenant_id: int = Depends(require_tenant),
                     user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.add_miles(db, tenant_id, trip_id, **_actor(user), **body.model_dump())
    await db.commit()
    return await service.trip_work(db, tenant_id, trip_id)


@router.post("/trips/{trip_id}/hours", status_code=status.HTTP_201_CREATED)
async def post_hours(trip_id: int, body: HoursBody, tenant_id: int = Depends(require_tenant),
                     user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.add_hours(db, tenant_id, trip_id, **_actor(user), **body.model_dump())
    await db.commit()
    return await service.trip_work(db, tenant_id, trip_id)


@router.post("/trip-miles/{row_id}/void", status_code=status.HTTP_204_NO_CONTENT)
async def void_miles(row_id: int, tenant_id: int = Depends(require_tenant),
                     user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.void_work(db, tenant_id, TripMiles, row_id, **_actor(user))
    await db.commit()


@router.post("/work-hours/{row_id}/void", status_code=status.HTTP_204_NO_CONTENT)
async def void_hours(row_id: int, tenant_id: int = Depends(require_tenant),
                     user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.void_work(db, tenant_id, WorkHours, row_id, **_actor(user))
    await db.commit()


@router.get("/loads/{load_id}/pod-reviews")
async def get_pod_reviews(load_id: int, tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    return {"items": await service.pod_reviews(db, tenant_id, load_id)}


@router.post("/loads/{load_id}/pod/{pod_id}/review", status_code=status.HTTP_201_CREATED)
async def post_pod_review(load_id: int, pod_id: int, body: PodReviewBody, tenant_id: int = Depends(require_tenant),
                          user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.add_pod_review(db, tenant_id, load_id, pod_id, decision=body.decision, note=body.note, **_actor(user))
    await db.commit()
    return {"items": await service.pod_reviews(db, tenant_id, load_id)}


@router.get("/people/{person_id}/pay-periods")
async def get_person_pay_periods(person_id: int, tenant_id: int = Depends(require_tenant),
                                 db: AsyncSession = Depends(get_tenant_db), platform_db: AsyncSession = Depends(get_db)):
    """Every pay period from the Person's first week, with its pay date. Read only: nothing is saved."""
    tenant = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    try:
        return await pay_upcoming.person_pay_periods(
            db, tenant_id, person_id, company_country=tenant.country_code if tenant else None, today=date.today())
    finally:
        await db.rollback()


@router.get("/pay-runs")
async def get_pay_runs(tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    return {"items": await service.list_pay_runs(db, tenant_id)}


@router.post("/pay-runs", status_code=status.HTTP_201_CREATED)
async def post_pay_run(body: PayRunBody, tenant_id: int = Depends(require_tenant),
                       user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db),
                       platform_db: AsyncSession = Depends(get_db)):
    tenant = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    run_id = await service.create_pay_run(db, tenant_id, **_actor(user), **body.model_dump(),
                                          company_country=tenant.country_code if tenant else None)
    await db.commit()
    return await service.get_pay_run(db, tenant_id, run_id)


@router.get("/pay-runs/{run_id}")
async def get_pay_run(run_id: int, tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    return await service.get_pay_run(db, tenant_id, run_id)


@router.get("/pay-runs/{run_id}/view", response_class=HTMLResponse)
async def get_pay_run_view(run_id: int, tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    """The pay run page: draft warnings once, then the people; each opens that person's statement."""
    return HTMLResponse(render_run_html(await service.get_pay_run(db, tenant_id, run_id)))


@router.get("/pay-runs/{run_id}/statements/{statement_id}/view", response_class=HTMLResponse)
async def get_pay_statement_view(run_id: int, statement_id: int, tenant_id: int = Depends(require_tenant),
                                 db: AsyncSession = Depends(get_tenant_db)):
    """The statement as a page, in the approved Payroll design (docs/payroll/oo-settlement-statement-v1.html)."""
    run = await service.get_pay_run(db, tenant_id, run_id)
    statement = next((x for x in run["statements"] if x["id"] == statement_id), None)
    if statement is None:
        raise HTTPException(status_code=404, detail="Statement not found")
    return HTMLResponse(render_statement_html(statement, run))


@router.post("/pay-runs/{run_id}/void")
async def post_void_pay_run(run_id: int, tenant_id: int = Depends(require_tenant),
                            user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    await service.void_pay_run(db, tenant_id, run_id, **_actor(user))
    await db.commit()
    return await service.get_pay_run(db, tenant_id, run_id)


class ChargeBody(_Body):
    person_id: int
    type_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    reason: Text
    total: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    per_pay: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: Literal["CAD", "USD"]
    start_date: date


class CancelChargeBody(_Body):
    reason: Text


async def _charges(db: AsyncSession, tenant_id: int) -> dict:
    return {"items": await pay_charges.list_charges(db, tenant_id), "types": await pay_charges.list_types(db, tenant_id)}


def _charge_refusal(exc: pay_charges.ChargeError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail={"detail": exc.message, "code": exc.code})


@router.get("/pay-charges")
async def get_pay_charges(tenant_id: int = Depends(require_tenant), db: AsyncSession = Depends(get_tenant_db)):
    """Every charge with total, paid, left and the pays that took it."""
    return await _charges(db, tenant_id)


@router.post("/pay-charges", status_code=status.HTTP_201_CREATED)
async def post_pay_charge(body: ChargeBody, tenant_id: int = Depends(require_tenant),
                          user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await pay_charges.add_charge(db, tenant_id, **_actor(user), **body.model_dump())
    except pay_charges.ChargeError as exc:
        raise _charge_refusal(exc) from exc
    await db.commit()
    return await _charges(db, tenant_id)


@router.post("/pay-charges/{charge_id}/cancel")
async def post_cancel_pay_charge(charge_id: int, body: CancelChargeBody, tenant_id: int = Depends(require_tenant),
                                 user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await pay_charges.cancel_charge(db, tenant_id, charge_id, reason=body.reason, **_actor(user))
    except pay_charges.ChargeError as exc:
        raise _charge_refusal(exc) from exc
    await db.commit()
    return await _charges(db, tenant_id)
