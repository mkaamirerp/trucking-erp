from __future__ import annotations

from fastapi import APIRouter, Depends

from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.models.person_application import APPLICATION_TYPES
from app.services.people_directory.approval import FORBIDDEN_OCCUPATIONAL_ROLE_CODES

router = APIRouter(
    prefix="/api/v1/meta",
    tags=["Meta"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/roles")
async def list_roles(_: int = Depends(require_tenant)):
    """Occupational roles assignable on onboarding approval (not workspace Root Admin)."""
    occupational = APPLICATION_TYPES - FORBIDDEN_OCCUPATIONAL_ROLE_CODES
    return sorted(occupational)
