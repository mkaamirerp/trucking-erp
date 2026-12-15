"""One fail-CLOSED Casbin gate on every API route (rows 19 and 20).

``attach_route_gate(app)`` adds ``route_capability_gate`` to EVERY ``APIRoute``. Switch off (``casbin_enforcement``
false): unrestricted requests retain the existing per-route checks (``is_tenant_admin``, ``require_fuel_capability`` ...)
exactly as before. A trusted read_only workspace is always restricted first and its
permitted historical reads still require authorization. Switch on, a request passes only if its exact (METHOD, path) is

* in ``PUBLIC_ROUTES`` (explicit, documented in ``app/authz/routes.py``), or
* in ``SELF_SERVICE_ROUTES`` (signed in + tenant resolved, no capability), or
* bound to a capability (``binding.pair``) that Casbin allows for the caller (stored Access Policies, then role defaults).

Everything else is denied: unbound routes, an unbound method on a bound path, ``binding.pair is None`` that is not
classified above, and an unresolved tenant. The existing checks still run after the gate, so until they are retired the
gate can only add denials.
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from fastapi.dependencies.utils import get_parameterless_sub_dependant
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.enforce import _closed, authorize_capability
from app.authz.routes import PUBLIC_ROUTES, ROUTE_BINDINGS, SELF_SERVICE_ROUTES
from app.authz.workspace_restrictions import enforce_workspace_restriction
from app.core.config import settings
from app.core.database import get_db
from app.deps.auth import get_current_user

GATE_NAME = "route_capability_gate"


async def route_capability_gate(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    read_only = enforce_workspace_restriction(request)
    if not settings.casbin_enforcement and not read_only:
        return
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if not path:
        _closed("AUTHZ_FORBIDDEN", "route_unresolved")
    key = (request.method.upper(), path)

    if key in PUBLIC_ROUTES:
        return

    # Every non-public route needs a resolved tenant; no fallback or inference.
    tenant_id = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        _closed("AUTHZ_FORBIDDEN", "tenant_unresolved")

    if key in SELF_SERVICE_ROUTES:
        user = await get_current_user(request, db)
        if read_only and int(user.tenant_id) != int(tenant_id):
            _closed("AUTHZ_FORBIDDEN", "cross_tenant")
        return

    binding = ROUTE_BINDINGS.get(key)
    if binding is None or binding.pair is None:
        _closed("AUTHZ_FORBIDDEN", "route_not_bound")

    user = await get_current_user(request, db)
    await authorize_capability(user, int(tenant_id), binding.pair[0], binding.pair[1])


def attach_route_gate(app: FastAPI) -> int:
    """Insert the gate into EVERY APIRoute (idempotent). Returns the number of routes newly attached."""
    attached = 0
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if any(getattr(d.call, "__name__", "") == GATE_NAME for d in route.dependant.dependencies):
            continue
        route.dependant.dependencies.insert(
            0, get_parameterless_sub_dependant(depends=Depends(route_capability_gate), path=route.path_format)
        )
        attached += 1
    return attached
