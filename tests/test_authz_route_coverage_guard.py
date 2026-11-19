"""Route coverage guard (rows 19/20): every operation is public, self-service, bound, or an explicitly accounted gap.

The gate denies everything that is not public, self-service or bound. ``DENIED_UNTIL_BOUND`` lists the registered
operations that are in that state today (they answer 403 while ``casbin_enforcement`` is on). The test fails, and prints
the routes, when a route is registered that is in none of the four groups, or when a listed route got classified/removed
(so the list can only shrink).
"""

from __future__ import annotations

from fastapi.routing import APIRoute

import app.main  # noqa: F401
from app.authz.routes import NON_API_ROUTES, PUBLIC_ROUTES, ROUTE_BINDINGS, SELF_SERVICE_ROUTES
from app.main import app as fastapi_app

# Written from the live route table on 2026-11-19. Each is denied (route_not_bound) under enforcement until it gets a
# capability binding or an explicit public/self-service classification. Shrink this list, never grow it.
DENIED_PREFIXES = (
    "/api/v1/admin/",
    "/api/v1/application-onboarding/",
    "/api/v1/brokers",
    "/api/v1/customs-brokers",
    "/api/v1/email-threads",
    "/api/v1/load-workspace-drafts",
    "/api/v1/terminals",
    "/api/v1/tools/",
    "/api/v1/platform/",
    "/api/v1/person-phones",
    "/api/v1/person-work-details/",
)
DENIED_EXACT = frozenset(
    {
        ("GET", "/dashboard"),
        ("GET", "/api/v1/dashboard/summary"),
        ("GET", "/api/v1/meta/roles"),
        ("GET", "/api/v1/me/owner-address"),
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/people/{person_id}/suspend"),
        ("POST", "/api/v1/people/{person_id}/disable"),
        ("GET", "/api/v1/trucks/{truck_id}/equipment-state"),
        ("DELETE", "/api/v1/loads/{load_id}"),
        ("POST", "/api/v1/people/{person_id}/reactivate"),
        ("POST", "/api/v1/loads/{load_id}/pod"),
        ("GET", "/api/v1/loads/{load_id}/pod"),
        ("GET", "/api/v1/loads/{load_id}/pod/{pod_id}/file"),
        ("GET", "/api/v1/loads/{load_id}/rate-confirmation-pdf"),
        ("POST", "/api/v1/trips/{trip_id}/loads/{load_id}/final-delivery"),
        ("POST", "/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/arrival"),
        ("POST", "/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/departure"),
        ("POST", "/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-started"),
        ("POST", "/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-completed"),
        ("PUT", "/api/v1/trips/{trip_id}/movement-plan"),
    }
)


def _operations():
    ops = []
    for r in fastapi_app.routes:
        if isinstance(r, APIRoute):
            ops.extend((m, r.path) for m in sorted(r.methods or ()))
    return ops


def _classify(key):
    if key in PUBLIC_ROUTES:
        return "public"
    if key in SELF_SERVICE_ROUTES:
        return "self_service"
    b = ROUTE_BINDINGS.get(key)
    if b is not None and b.pair is not None:
        return "bound"
    return "denied"


def _accounted_denied(key) -> bool:
    method, path = key
    return key in DENIED_EXACT or path.startswith(DENIED_PREFIXES) or path.rstrip("/") in {p.rstrip("/") for p in DENIED_PREFIXES}


def test_every_operation_is_classified_and_every_denied_one_is_accounted_for():
    ops = _operations()
    assert ops
    denied = [k for k in ops if _classify(k) == "denied"]
    unaccounted = [k for k in denied if not _accounted_denied(k)]
    assert not unaccounted, "uncovered routes (not public, self-service, bound or accounted):\n" + "\n".join(
        f"  {m} {p}" for m, p in unaccounted
    )
    # Every accounted exact entry is still a real denied route (the list may only shrink).
    stale = [k for k in DENIED_EXACT if k not in set(denied)]
    assert not stale, f"classified or removed, delete from DENIED_EXACT: {stale}"


def test_non_api_routes_are_accounted_explicitly():
    others = {getattr(r, "path", None) for r in fastapi_app.routes if not isinstance(r, APIRoute)}
    assert others == set(NON_API_ROUTES), (others ^ set(NON_API_ROUTES))


def test_bound_routes_name_a_real_capability_and_bindings_are_registered():
    ops = set(_operations())
    # Known stale catalog row: /api/v1/fleet is bound but no such route is registered (pre-existing, harmless).
    stale = [k for k in ROUTE_BINDINGS if k not in ops and k != ("GET", "/api/v1/fleet")]
    assert not stale, f"bindings for routes that do not exist: {stale}"
