"""One Casbin gate for every inspected route (rows 19 and 20).

``attach_route_gate(app)`` adds ``route_capability_gate`` to every route that has a capability binding in
``app/authz/routes.py``. Switch off (``casbin_enforcement`` false): the gate does nothing and the existing per-route
checks (``is_tenant_admin``, ``require_fuel_capability`` ...) decide, exactly as before. Switch on: the gate asks
Casbin (stored Access Policies, then the enforced role defaults); the existing checks still run after it, so the gate
can only ever add a denial until those checks are retired.
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from fastapi.dependencies.utils import get_parameterless_sub_dependant
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.enforce import authorize_capability
from app.authz.routes import ROUTE_BINDINGS
from app.core.config import settings
from app.core.database import get_db
from app.deps.auth import get_current_user

GATE_NAME = "route_capability_gate"


async def route_capability_gate(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    if not settings.casbin_enforcement:
        return
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    binding = ROUTE_BINDINGS.get((request.method.upper(), path)) if path else None
    if binding is None or binding.pair is None:
        return
    user = await get_current_user(request, db)
    tenant_id = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        return
    await authorize_capability(user, int(tenant_id), binding.pair[0], binding.pair[1])


def attach_route_gate(app: FastAPI) -> int:
    """Insert the gate into every APIRoute that has at least one bound capability. Returns the count."""
    bound_paths = {path for (_method, path), b in ROUTE_BINDINGS.items() if b.pair is not None}
    attached = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or route.path not in bound_paths:
            continue
        if any(getattr(d.call, "__name__", "") == GATE_NAME for d in route.dependant.dependencies):
            continue
        route.dependant.dependencies.insert(
            0, get_parameterless_sub_dependant(depends=Depends(route_capability_gate), path=route.path_format)
        )
        attached += 1
    return attached
