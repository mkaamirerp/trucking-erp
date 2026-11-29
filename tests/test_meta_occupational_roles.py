"""Meta API occupational role list (People SoT Checkpoint 1B)."""

from app.models.person_application import JOB_ROLE_CODES
from app.routers.meta import list_roles
from app.services.people_directory.approval import FORBIDDEN_OCCUPATIONAL_ROLE_CODES


async def test_list_roles_excludes_workspace_authority_codes() -> None:
    roles = await list_roles(_=1)
    assert "OWNER" not in roles
    for forbidden in FORBIDDEN_OCCUPATIONAL_ROLE_CODES:
        assert forbidden not in roles
    assert roles == sorted(JOB_ROLE_CODES - FORBIDDEN_OCCUPATIONAL_ROLE_CODES)
