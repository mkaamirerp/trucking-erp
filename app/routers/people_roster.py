"""People roster: the dispatch roster list (People ACTIVE + DRIVER role), keyed by person.

Row 1 (Decision D): replaces ``GET /api/v1/drivers``. The ``drivers`` table is retired
(row 1); the roster id is the Person id.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.person import Person
from app.schemas.driver import DriverListOut
from app.services.people_directory.read_models import dispatch_roster_stmt, person_to_roster_row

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
    """Dispatch roster: people with the DRIVER role (ACTIVE only by default). ``id`` is the Person id."""
    stmt = dispatch_roster_stmt(tenant_id=tenant_id, include_inactive=include_inactive)
    if q:
        qq = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Person.first_name.ilike(qq),
                Person.last_name.ilike(qq),
                Person.email.ilike(qq),
                Person.phone.ilike(qq),
            )
        )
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

    people = list(result.scalars().all())
    from app.services.person_credentials import batch_current_cdl_for_people

    cdl_by_person = await batch_current_cdl_for_people(
        db, tenant_id=tenant_id, person_ids={int(p.id) for p in people}
    )
    try:
        return [person_to_roster_row(p, cdl=cdl_by_person.get(int(p.id))) for p in people]
    except ValidationError as e:
        logger.exception("list_drivers serialization failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "detail": "Driver list could not be serialized.",
                "code": "DRIVERS_LIST_SERIALIZE_ERROR",
            },
        ) from e
