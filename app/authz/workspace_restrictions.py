"""Commercial read-only HTTP restriction, independent of the Casbin rollout switch.

The trusted workspace resolver owns access_mode. This module only narrows actions.
It never assigns a billing state or grants a user's permission. Existing security
holds and setup/recovery middleware remain authoritative.

Activation awaits the billing resolver and the complete archive route/job audit.
"""
from typing import NoReturn

from fastapi import HTTPException, Request

from app.authz.routes import ROUTE_BINDINGS

# Exact route templates reviewed as historical reads. Expanding this list needs
# an effect review of the handler and its service, not just checking GET.
HISTORICAL_READ_ROUTES = frozenset(
    ("GET", "/api/v1" + path)
    for path in (
        "/loads",
        "/loads/{load_id}",
        "/loads/{load_id}/custody",
        "/loads/{load_id}/custody-events",
        "/loads/{load_id}/notes",
        "/loads/{load_id}/pod",
        "/loads/{load_id}/pod/{pod_id}/file",
        "/loads/{load_id}/rate-confirmation-pdf",
        "/trips",
        "/trips/{trip_id}",
        "/trucks",
        "/trucks/{truck_id}",
        "/trailers",
        "/trailers/{trailer_id}",
        "/pay-runs",
        "/pay-runs/{run_id}",
        "/tolls/files",
        "/tolls/files/{batch_id}",
    )
)

# These retain their existing authentication, owner and token checks. Do not
# exempt all /auth/*, SELF_SERVICE_ROUTES, or PUBLIC_ROUTES.
RECOVERY_ROUTES = frozenset({
    ("GET", "/api/v1/me"),
    ("GET", "/api/v1/recovery/status"),
    ("POST", "/api/v1/recovery/request"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/login-step-up/issue"),
    ("POST", "/api/v1/auth/login-step-up/verify"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/forgot-password"),
    ("POST", "/api/v1/auth/reset-password"),
})


def enforce_workspace_restriction(request: Request) -> bool:
    """Return True for read-only requests that must still undergo authorization.

    Returns False for modes governed by existing middleware. The caller must run
    this before consulting casbin_enforcement. Client input cannot set this mode.
    """
    if getattr(request.state, "access_mode", None) != "read_only":
        return False

    def deny(reason: str) -> NoReturn:
        raise HTTPException(403, detail={
            "code": "WORKSPACE_RESTRICTED",
            "mode": "read_only",
            "reason": reason,
            "message": "This workspace is read-only.",
        })

    if getattr(request.state, "tenant_id", None) is None:
        deny("tenant_unresolved")
    path = getattr(request.scope.get("route"), "path", None)
    if not path:
        deny("route_unresolved")
    key = (request.method.upper(), path)
    if key in RECOVERY_ROUTES:
        return True
    binding = ROUTE_BINDINGS.get(key)
    if (
        key in HISTORICAL_READ_ROUTES
        and binding is not None
        and binding.pair is not None
        and binding.kind == "read"
        and binding.action == "view"
    ):
        return True
    deny("action_not_available")
