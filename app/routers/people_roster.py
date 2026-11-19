"""People roster: the dispatch roster list (People ACTIVE + DRIVER role), keyed by person.

Row 1 (Decision D): replaces ``GET /api/v1/drivers``. The ``drivers`` table is kept only
because Payroll still has foreign keys to it; nothing writes to it through the API any more.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.driver import Driver
from app.models.person import Person
from app.schemas.driver import DriverListOut, driver_row_to_list_out
from app.services.people_workspace import (
    apply_people_first_dispatch_roster_filters,
    batch_people_for_operational_drivers,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/people-roster", tags=["people"])


@router.get("", response_model=list[DriverListOut])
async def list_drivers(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    limit: int = 50,
    offset: int = 0,
    q: str | None = None,
    include_inactive: bool = False,
):
    """Dispatch roster: operational ``drivers.id`` with People ACTIVE + DRIVER role when linked."""
    stmt = select(Driver).where(Driver.tenant_id == tenant_id).order_by(Driver.id.desc())
    stmt = apply_people_first_dispatch_roster_filters(
        stmt, tenant_id=tenant_id, include_inactive=include_inactive
    )

    if q:
        qq = f"%{q.strip()}%"
        linked_people_driver_ids = (
            select(Driver.id)
            .join(
                Person,
                and_(
                    Person.tenant_id == Driver.tenant_id,
                    Person.id == Driver.person_id,
                ),
            )
            .where(
                Driver.tenant_id == tenant_id,
                or_(
                    Person.first_name.ilike(qq),
                    Person.last_name.ilike(qq),
                    Person.email.ilike(qq),
                    Person.phone.ilike(qq),
                ),
            )
        )
        stmt = stmt.where(Driver.id.in_(linked_people_driver_ids))

    stmt = stmt.offset(offset).limit(limit)

    try:
        result = await db.execute(stmt)
    except SQLAlchemyError as e:
        logger.exception("list_drivers database error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "detail": "Driver list could not be loaded (database error).",
                "code": "DRIVERS_LIST_DB_ERROR",
            },
        ) from e

    rows = list(result.scalars().all())
    people_by_id = await batch_people_for_operational_drivers(db, tenant_id, rows)
    person_ids = {int(d.person_id) for d in rows if d.person_id is not None}
    from app.services.person_credentials import batch_current_cdl_for_people

    cdl_by_person = await batch_current_cdl_for_people(db, tenant_id=tenant_id, person_ids=person_ids)
    try:
        return [
            driver_row_to_list_out(
                d,
                person=people_by_id.get(int(d.person_id)) if d.person_id is not None else None,
                cdl=cdl_by_person.get(int(d.person_id)) if d.person_id is not None else None,
            )
            for d in rows
        ]
    except ValidationError as e:
        logger.exception("list_drivers serialization failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "detail": "Driver list could not be serialized.",
                "code": "DRIVERS_LIST_SERIALIZE_ERROR",
            },
        ) from e
