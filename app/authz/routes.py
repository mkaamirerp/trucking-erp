"""Capability bindings for inspected routes. Not attached to FastAPI."""

from __future__ import annotations

from dataclasses import dataclass

from app.authz.catalog import CAPABILITIES
from app.authz.spec import CatalogError

_API = "/api/v1"


@dataclass(frozen=True)
class RouteBinding:
    method: str
    path: str
    module: str
    resource: str | None
    action: str | None
    kind: str
    entitlement: str | None
    note: str = ""

    @property
    def pair(self) -> tuple[str, str] | None:
        if self.resource is None:
            return None
        return (self.resource, self.action or "")


def _bind(
    method: str,
    path: str,
    module: str,
    resource: str | None,
    action: str | None,
    kind: str,
    entitlement: str | None,
    note: str = "",
) -> RouteBinding:
    if (resource is None) != (action is None):
        raise CatalogError(f"{method} {path} has a partial capability")
    if resource is not None and (resource, action) not in CAPABILITIES:
        raise CatalogError(f"{method} {path} references unknown {resource}/{action}")
    return RouteBinding(method, path, module, resource, action, kind, entitlement, note)


def _fuel(method: str, path: str, resource: str, action: str) -> RouteBinding:
    return _bind(
        method,
        f"{_API}{path}",
        "fuel",
        resource,
        action,
        "admin",
        "admin_sensitive",
        "Live gate is require_fuel_capability, which is tenant-admin only.",
    )


_FUEL_VIEW = ("fuel.providers", "view")
_FUEL_MANAGE = ("fuel.providers", "manage")
_FUEL_TEST = ("fuel.providers", "test_connection")
_FUEL_SYNC = ("fuel.providers", "sync")
_REVIEW_VIEW = ("fuel.review", "view")
_REVIEW_MANAGE = ("fuel.review", "manage")
_RECON_VIEW = ("fuel.reconciliation", "view")
_RECON_RUN = ("fuel.reconciliation", "run")

# Paths and capabilities taken from app/routers/fuel.py dependencies, not from the URL noun.
_FUEL_ROUTES: tuple[tuple[str, str, tuple[str, str]], ...] = (
    ("GET", "/fuel/providers", _FUEL_VIEW),
    ("GET", "/fuel/providers/{provider_code}", _FUEL_VIEW),
    ("GET", "/fuel/provider-connections", _FUEL_VIEW),
    ("POST", "/fuel/provider-connections", _FUEL_MANAGE),
    ("GET", "/fuel/provider-connections/{connection_id}", _FUEL_VIEW),
    ("PUT", "/fuel/provider-connections/{connection_id}", _FUEL_MANAGE),
    ("POST", "/fuel/provider-connections/{connection_id}/test", _FUEL_TEST),
    ("POST", "/fuel/provider-connections/{connection_id}/sync", _FUEL_SYNC),
    ("GET", "/fuel/dashboard/stats", _REVIEW_VIEW),
    ("GET", "/fuel/processed", _REVIEW_VIEW),
    ("GET", "/fuel/processed/{batch_id}", _REVIEW_VIEW),
    ("GET", "/fuel/review/queue", _REVIEW_VIEW),
    ("GET", "/fuel/review/batches/{batch_id}", _REVIEW_VIEW),
    ("GET", "/fuel/review/batches/{batch_id}/document", _REVIEW_VIEW),
    ("POST", "/fuel/review/batches/{batch_id}/start", _REVIEW_MANAGE),
    ("POST", "/fuel/review/batches/{batch_id}/rows/{entity_type}/{entity_id}/confirm", _REVIEW_MANAGE),
    ("POST", "/fuel/review/batches/{batch_id}/process", _REVIEW_MANAGE),
    ("GET", "/fuel/reconciliation/batches/{batch_id}", _RECON_VIEW),
    ("POST", "/fuel/reconciliation/batches/{batch_id}/run", _RECON_RUN),
    ("POST", "/fuel/bvd/imports", _REVIEW_MANAGE),
    ("GET", "/fuel/bvd/imports", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/history", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/completed-basic", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/rows", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/source-reconciliation", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/summary", _REVIEW_VIEW),
    ("POST", "/fuel/bvd/imports/{import_id}/save-review", _REVIEW_MANAGE),
    ("POST", "/fuel/bvd/imports/{import_id}/process", _REVIEW_MANAGE),
    ("POST", "/fuel/bvd/imports/{import_id}/discard", _REVIEW_MANAGE),
    ("GET", "/fuel/charge-categories", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/canonical-transactions", _REVIEW_VIEW),
    ("POST", "/fuel/bvd/imports/{import_id}/classify-canonical", _REVIEW_MANAGE),
    ("PATCH", "/fuel/transactions/{transaction_id}/classification", _REVIEW_MANAGE),
    ("GET", "/fuel/bvd/imports/{import_id}/classification-summary", _REVIEW_VIEW),
    ("GET", "/fuel/bvd/imports/{import_id}/classification-unresolved-groups", _REVIEW_VIEW),
    ("POST", "/fuel/bvd/imports/{import_id}/classification-reason-group", _REVIEW_MANAGE),
    ("GET", "/fuel/bvd/imports/{import_id}/classification-audit", _REVIEW_VIEW),
    ("GET", "/fuel/nationwide/history", _REVIEW_VIEW),
    ("GET", "/fuel/nationwide/imports/{import_id}/completed-basic", _REVIEW_VIEW),
    ("POST", "/fuel/nationwide/imports", _REVIEW_MANAGE),
    ("GET", "/fuel/nationwide/imports/{import_id}/rows", _REVIEW_VIEW),
    ("GET", "/fuel/nationwide/imports/{import_id}/source-reconciliation", _REVIEW_VIEW),
    ("GET", "/fuel/nationwide/imports/{import_id}/summary", _REVIEW_VIEW),
    ("POST", "/fuel/nationwide/imports/{import_id}/save-review", _REVIEW_MANAGE),
    ("POST", "/fuel/nationwide/imports/{import_id}/process", _REVIEW_MANAGE),
    ("POST", "/fuel/nationwide/imports/{import_id}/discard", _REVIEW_MANAGE),
    ("GET", "/fuel/nationwide/imports/{import_id}/document", _REVIEW_VIEW),
    ("POST", "/fuel/manual-entry/stages", _REVIEW_MANAGE),
    ("POST", "/fuel/manual-entry/stages/receipt", _REVIEW_MANAGE),
    ("GET", "/fuel/manual-entry/stages/{stage_id}", _REVIEW_VIEW),
    ("PATCH", "/fuel/manual-entry/stages/{stage_id}", _REVIEW_MANAGE),
    ("POST", "/fuel/manual-entry/stages/{stage_id}/validate", _REVIEW_MANAGE),
    ("POST", "/fuel/manual-entry/stages/{stage_id}/process", _REVIEW_MANAGE),
    ("POST", "/fuel/manual-entry/stages/{stage_id}/discard", _REVIEW_MANAGE),
    ("GET", "/fuel/bvd/imports/{import_id}/document", _REVIEW_VIEW),
)


def _rows() -> tuple[RouteBinding, ...]:
    rows: list[RouteBinding] = [
        _bind("GET", "/healthz", "platform", None, None, "infrastructure", None),
        _bind("GET", f"{_API}/healthz", "platform", None, None, "infrastructure", None),
        _bind("GET", f"{_API}/me", "self", None, None, "self_service", None),
        _bind("PATCH", f"{_API}/me/preferences", "self", None, None, "self_service", None),
        _bind("POST", f"{_API}/auth/workspaces", "self", None, None, "self_service", None, "Creating a workspace is not an operational write."),
    ]
    rows.extend(_fuel(method, path, pair[0], pair[1]) for method, path, pair in _FUEL_ROUTES)
    rows.extend(
        (
            _bind("POST", f"{_API}/loads", "loads", "loads.records", "create", "write", None),
            _bind("GET", f"{_API}/loads", "loads", "loads.records", "view", "read", None),
            _bind("POST", f"{_API}/loads/parse-document", "loads", "loads.documents", "parse", "write", None, "Parsing a document is not a load create."),
            _bind("GET", f"{_API}/loads/{{load_id}}", "loads", "loads.records", "view", "read", None),
            _bind("PATCH", f"{_API}/loads/{{load_id}}", "loads", "loads.records", "update", "write", None, "status=ready on this PATCH stays rejected by the load service."),
            _bind("POST", f"{_API}/loads/{{load_id}}/confirm-document-snapshot", "loads", "loads.documents", "confirm", "write", None),
            _bind(
                "POST",
                f"{_API}/loads/{{load_id}}/rate-confirmation-revised-attachment",
                "loads",
                "loads.records",
                "update",
                "write",
                None,
                "Attach revised rate confirmation PDF without changing load fields.",
            ),
            _bind(
                "POST",
                f"{_API}/loads/{{load_id}}/rate-confirmation-reparse",
                "loads",
                "loads.documents",
                "parse",
                "write",
                None,
                "Re-parse suggests changes and does not update the load.",
            ),
            _bind(
                "POST",
                f"{_API}/loads/{{load_id}}/rate-confirmation-reparse/save",
                "loads",
                "loads.records",
                "update",
                "write",
                None,
                "Save writes the form, replaces the one verified JSON, and stores the revised PDF.",
            ),
            _bind("POST", f"{_API}/loads/{{load_id}}/mark-ready", "loads", "loads.records", "mark_ready", "write", None, "Draft-to-ready rules stay in mark_load_ready."),
            _bind("POST", f"{_API}/loads/{{load_id}}/cancel", "loads", "loads.records", "cancel", "write", None),
            _bind("POST", f"{_API}/load-workspace-drafts/{{draft_id}}/promote", "loads", "loads.records", "create", "write", None, "Workspace promotion creates a ready load."),
            _bind("POST", f"{_API}/load-workspace-drafts/{{draft_id}}/parse-document", "loads", "loads.documents", "parse", "write", None),
            _bind("POST", f"{_API}/trucks/{{truck_id}}/equipment-state", "assets", "assets.trucks", "manage", "write", None, "Physical equipment attachment changes."),
            _bind("POST", f"{_API}/trucks/{{truck_id}}/confirm-current", "assets", "assets.trucks", "manage", "write", None, "Explicit equipment confirmation."),
            _bind("GET", f"{_API}/loads/{{load_id}}/custody", "loads", "loads.custody", "view", "read", None),
            _bind("GET", f"{_API}/loads/{{load_id}}/custody-events", "loads", "loads.custody", "view", "read", None),
            _bind(
                "POST",
                f"{_API}/loads/{{load_id}}/custody-events/{{event_id}}/correct",
                "dispatch",
                "trips.custody",
                "transition",
                "write",
                None,
                "Custody correction append-only; rules in load_custody_transitions.",
            ),
            _bind("GET", f"{_API}/loads/{{load_id}}/notes", "loads", "loads.notes", "view", "read", None),
            _bind("POST", f"{_API}/loads/{{load_id}}/notes", "loads", "loads.notes", "create", "write", None),
            _bind("GET", f"{_API}/loads/{{load_id}}/pod", "loads", "loads.pod", "view", "read", None),
            _bind("GET", f"{_API}/loads/{{load_id}}/pod/{{pod_id}}/file", "loads", "loads.pod", "view", "read", None),
            _bind("POST", f"{_API}/loads/{{load_id}}/pod", "loads", "loads.pod", "add", "write", None),
            _bind("GET", f"{_API}/loads/{{load_id}}/rate-confirmation-pdf", "loads", "loads.documents", "view", "read", None),
            # Pay routes (app/routers/pay.py) reuse existing capabilities; the router also requires tenant admin.
            _bind("GET", f"{_API}/loads/{{load_id}}/pod-reviews", "loads", "loads.pod", "view", "read", None),
            _bind("POST", f"{_API}/loads/{{load_id}}/pod/{{pod_id}}/review", "loads", "loads.pod", "add", "write", None),
            _bind("GET", f"{_API}/trips/{{trip_id}}/work", "dispatch", "trips.records", "view", "read", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/miles", "dispatch", "trips.execution", "signal", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/hours", "dispatch", "trips.execution", "signal", "write", None),
            _bind("POST", f"{_API}/trip-miles/{{row_id}}/void", "dispatch", "trips.execution", "signal", "write", None),
            _bind("POST", f"{_API}/work-hours/{{row_id}}/void", "dispatch", "trips.execution", "signal", "write", None),
            _bind("GET", f"{_API}/pay-runs", "payroll", "payroll.runs", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/pay-runs/{{run_id}}", "payroll", "payroll.runs", "view", "read", "admin_sensitive"),
            _bind("POST", f"{_API}/pay-runs", "payroll", "payroll.runs", "manage", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/pay-runs/{{run_id}}/void", "payroll", "payroll.runs", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/pay-charges", "payroll", "payroll.runs", "view", "read", "admin_sensitive"),
            _bind("POST", f"{_API}/pay-charges", "payroll", "payroll.runs", "manage", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/pay-charges/{{charge_id}}/cancel", "payroll", "payroll.runs", "manage", "admin", "admin_sensitive"),
            _bind(
                "GET",
                f"{_API}/audit-events/by-entity",
                "loads",
                "loads.records",
                "view",
                "read",
                None,
                "Load history only; other entity types are refused (400).",
            ),
            _bind(
                "DELETE",
                f"{_API}/loads/{{load_id}}",
                "loads",
                None,
                None,
                "domain_policy_unresolved",
                None,
                "Load Integrity I5 remains unresolved. On current main an existing Load returns 409 LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED. Casbin has no delete grant.",
            ),
            _bind("POST", f"{_API}/trips", "dispatch", "trips.records", "create", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/cancel", "dispatch", "trips.records", "cancel", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/complete", "dispatch", "trips.records", "complete", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads", "dispatch", "trips.membership", "manage", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/remove", "dispatch", "trips.membership", "manage", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/activate", "dispatch", "trips.membership", "manage", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/complete", "dispatch", "trips.membership", "manage", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/accept-custody", "dispatch", "trips.custody", "transition", "write", None, "Custody rules stay in the trip service."),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/yard-handoff", "dispatch", "trips.custody", "transition", "write", None, "Custody rules stay in the trip service."),
            _bind("POST", f"{_API}/trips/{{trip_id}}/loads/{{load_id}}/take-custody", "dispatch", "trips.custody", "transition", "write", None, "Custody rules stay in the trip service."),
            _bind("GET", f"{_API}/trips", "dispatch", "trips.records", "view", "read", None),
            _bind("GET", f"{_API}/trips/{{trip_id}}", "dispatch", "trips.records", "view", "read", None),
            _bind("PUT", f"{_API}/trips/{{trip_id}}/assignment", "dispatch", "trips.assignment", "manage", "write", None),
            _bind("PUT", f"{_API}/trips/{{trip_id}}/schedule", "dispatch", "trips.schedule", "manage", "write", None),
            _bind("POST", f"{_API}/trips/{{trip_id}}/execution-signal", "dispatch", "trips.execution", "signal", "write", None),
            _bind("GET", f"{_API}/dispatch/board", "dispatch", "dispatch.board", "view", "read", None, "Legacy board read, not operational authority."),
            _bind("POST", f"{_API}/future-movement-plans", "dispatch", "trips.records", "create", "write", None),
            _bind("GET", f"{_API}/future-movement-plans", "dispatch", "trips.records", "view", "read", None),
            _bind(
                "GET",
                f"{_API}/future-movement-plans/terminal-pool-loads",
                "dispatch",
                "trips.records",
                "view",
                "read",
                None,
            ),
            _bind("GET", f"{_API}/future-movement-plans/{{plan_id}}", "dispatch", "trips.records", "view", "read", None),
            _bind("PUT", f"{_API}/future-movement-plans/{{plan_id}}", "dispatch", "trips.records", "create", "write", None),
            _bind("POST", f"{_API}/future-movement-plans/{{plan_id}}/cancel", "dispatch", "trips.records", "cancel", "write", None),
            _bind("POST", f"{_API}/future-movement-plans/{{plan_id}}/convert", "dispatch", "trips.records", "create", "write", None),
            _bind(
                "POST",
                f"{_API}/future-movement-plans/loads/{{load_id}}/yard-drop-instruction",
                "dispatch",
                "trips.custody",
                "transition",
                "write",
                None,
            ),
            _bind("GET", f"{_API}/tolls/providers", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/files/upload", "tolls", "tolls.imports", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/files/csv", "tolls", "tolls.imports", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/files", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/files/{{batch_id}}", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/files/pdf", "tolls", "tolls.imports", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/pdf-reviews", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/pdf-reviews/{{batch_id}}", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("PATCH", f"{_API}/tolls/pdf-reviews/{{batch_id}}/rows/{{row_id}}", "tolls", "tolls.review", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/pdf-reviews/{{batch_id}}/process", "tolls", "tolls.review", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/manual-entry/stages", "tolls", "tolls.manual", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/manual-entry/stages", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/tolls/manual-entry/stages/{{stage_id}}", "tolls", "tolls.records", "view", "read", "admin_sensitive"),
            _bind("PATCH", f"{_API}/tolls/manual-entry/stages/{{stage_id}}", "tolls", "tolls.manual", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/manual-entry/stages/{{stage_id}}/validate", "tolls", "tolls.manual", "manage", "write", "admin_sensitive", "Validation changes stage state. It is not a read."),
            _bind("POST", f"{_API}/tolls/manual-entry/stages/{{stage_id}}/discard", "tolls", "tolls.manual", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/tolls/manual-entry/stages/{{stage_id}}/process", "tolls", "tolls.manual", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/people", "people", "people.directory", "view", "read", "admin_sensitive", "Live handler still requires tenant admin."),
            _bind("GET", f"{_API}/people/{{person_id}}/compensation-setup", "people", "people.compensation", "view", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/people/{{person_id}}/compensation-setup", "people", "people.compensation", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/oo-fuel-pricing", "people", "people.compensation", "view", "admin", "admin_sensitive"),
            _bind("PUT", f"{_API}/people/{{person_id}}/oo-fuel-pricing", "people", "people.compensation", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/driver-role-configuration", "people", "people.role_configuration", "view", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/people/{{person_id}}/driver-role-configuration", "people", "people.role_configuration", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/audit-log", "people", "people.audit", "view", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/hire-packets", "people", "people.hire_packets", "view", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/hire-packets/file", "people", "people.hire_packets", "view", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/request-documents", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/people-document-upload/session", "people", "people.directory", "view", "read", "people_documents"),
            _bind("POST", f"{_API}/people-document-upload/upload", "people", "people.directory", "manage", "write", "people_documents"),
            _bind("GET", f"{_API}/people/{{person_id}}", "people", "people.directory", "view", "read", "admin_sensitive", "Live handler still requires tenant admin."),
            _bind("PATCH", f"{_API}/people/{{person_id}}", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/licence/renew", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/licence/renewal/read", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/licence/temporary", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/licence/temporary/stage", "people", "people.directory", "manage", "write", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/licence/history", "people", "people.directory", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/driving-authorization", "people", "people.directory", "view", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/admin/company-profile", "admin", "tenant.company", "view", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/admin/person-setup-ui-mode", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/admin/doc-request-link-expiry", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/admin/operating-name", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/admin/offer-validity", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/admin/offer-validity", "admin", "tenant.company", "view", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/people/resolve-login-user/{{platform_user_id}}", "people", "people.account", "list", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/account", "people", "people.account", "list", "read", "admin_sensitive"),
            _bind("GET", f"{_API}/people/{{person_id}}/account/sign-in-security", "people", "people.signin_security", "view", "read", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/account/unlock-sign-in", "people", "people.signin_security", "unlock_sign_in", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/account/suspend", "people", "people.account", "suspend", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/account/reactivate", "people", "people.account", "reactivate", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/people/{{person_id}}/account/remove-workspace-access", "people", "people.account", "remove", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/people/{{person_id}}/account/access-level", "people", "people.access_level", "update_access_level", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/whatsapp-test/connection", "admin", "tenant.company", "view", "admin", "admin_sensitive"),
            _bind("PUT", f"{_API}/whatsapp-test/connection", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/whatsapp-test/subscribe", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/whatsapp-test/send", "admin", "tenant.company", "manage", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/whatsapp-test/messages", "admin", "tenant.company", "view", "admin", "admin_sensitive"),
            _bind("GET", f"{_API}/admin/broker-intake-settings", "admin", "tenant.broker_intake", "view", "admin", "admin_sensitive"),
            _bind("PATCH", f"{_API}/admin/broker-intake-settings", "admin", "tenant.broker_intake", "manage", "admin", "admin_sensitive"),
            _bind("POST", f"{_API}/trucks", "assets", "assets.trucks", "manage", "write", None),
            _bind("POST", f"{_API}/trucks/registration-read", "assets", "assets.trucks", "manage", "write", None),
            _bind("GET", f"{_API}/trucks/duplicate-check", "assets", "assets.trucks", "view", "read", None),
            _bind("POST", f"{_API}/trucks/{{unit_id}}/status", "assets", "assets.trucks", "manage", "write", None),
            _bind("GET", f"{_API}/trucks/{{unit_id}}/status-history", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/{{unit_id}}/permits", "assets", "assets.trucks", "view", "read", None),
            _bind("PUT", f"{_API}/trucks/{{unit_id}}/permits", "assets", "assets.trucks", "manage", "write", None),
            _bind("GET", f"{_API}/trucks/{{unit_id}}/files/{{doc_type}}", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/{{unit_id}}/files/{{doc_type}}/content", "assets", "assets.trucks", "view", "read", None),
            _bind("POST", f"{_API}/trucks/{{unit_id}}/files/{{doc_type}}", "assets", "assets.trucks", "manage", "write", None),
            _bind("POST", f"{_API}/trucks/{{unit_id}}/files/{{doc_type}}/email", "assets", "assets.trucks", "manage", "write", None),
            _bind("POST", f"{_API}/trucks/{{truck_id}}/registration-document", "assets", "assets.trucks", "manage", "write", None),
            _bind("POST", f"{_API}/trucks/{{truck_id}}/documents/from-application", "assets", "assets.trucks", "manage", "write", None, "Attaches approved Owner-Operator application equipment files to the truck."),
            _bind("GET", f"{_API}/trucks/{{truck_id}}/registration-document", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/{{truck_id}}/registration-document/file", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/owner-candidates", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/application-equipment", "assets", "assets.trucks", "manage", "write", None, "Reads approved Owner-Operator application evidence to prefill the create form."),
            _bind("GET", f"{_API}/trucks/asset-type-suggestions", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/vin-lookup/{{vin}}", "assets", "assets.trucks", "manage", "write", None),
            _bind("GET", f"{_API}/trucks/{{truck_id}}/suggested-trailer", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/{{truck_id}}/assignment-hints", "assets", "assets.trucks", "view", "read", None),
            _bind("GET", f"{_API}/trucks/{{truck_id}}", "assets", "assets.trucks", "view", "read", None),
            _bind("PATCH", f"{_API}/trucks/{{truck_id}}", "assets", "assets.trucks", "manage", "write", None),
            _bind("POST", f"{_API}/trailers", "assets", "assets.trailers", "manage", "write", None),
            _bind("POST", f"{_API}/trailers/registration-read", "assets", "assets.trailers", "manage", "write", None),
            _bind("GET", f"{_API}/trailers/duplicate-check", "assets", "assets.trailers", "view", "read", None),
            _bind("POST", f"{_API}/trailers/{{unit_id}}/status", "assets", "assets.trailers", "manage", "write", None),
            _bind("GET", f"{_API}/trailers/{{unit_id}}/status-history", "assets", "assets.trailers", "view", "read", None),
            _bind("GET", f"{_API}/trailers/{{unit_id}}/permits", "assets", "assets.trailers", "view", "read", None),
            _bind("PUT", f"{_API}/trailers/{{unit_id}}/permits", "assets", "assets.trailers", "manage", "write", None),
            _bind("GET", f"{_API}/trailers/{{unit_id}}/files/{{doc_type}}", "assets", "assets.trailers", "view", "read", None),
            _bind("GET", f"{_API}/trailers/{{unit_id}}/files/{{doc_type}}/content", "assets", "assets.trailers", "view", "read", None),
            _bind("POST", f"{_API}/trailers/{{unit_id}}/files/{{doc_type}}", "assets", "assets.trailers", "manage", "write", None),
            _bind("POST", f"{_API}/trailers/{{unit_id}}/files/{{doc_type}}/email", "assets", "assets.trailers", "manage", "write", None),
            _bind("POST", f"{_API}/trailers/{{trailer_id}}/registration-document", "assets", "assets.trailers", "manage", "write", None),
            _bind("POST", f"{_API}/trailers/{{trailer_id}}/documents/from-application", "assets", "assets.trailers", "manage", "write", None, "Attaches approved Owner-Operator application equipment files to the trailer."),
            _bind("GET", f"{_API}/trailers/{{trailer_id}}/registration-document", "assets", "assets.trailers", "view", "read", None),
            _bind("GET", f"{_API}/trailers/{{trailer_id}}/registration-document/file", "assets", "assets.trailers", "view", "read", None),
            _bind("GET", f"{_API}/trailers", "assets", "assets.trailers", "view", "read", None),
            _bind("GET", f"{_API}/trailers/{{trailer_id}}", "assets", "assets.trailers", "view", "read", None),
            _bind("PATCH", f"{_API}/trailers/{{trailer_id}}", "assets", "assets.trailers", "manage", "write", None),
            _bind("GET", f"{_API}/fleet", "assets", "assets.fleet", "view", "read", None),
            _bind("GET", f"{_API}/people-roster", "people", "people.driver_roster", "view", "read", None),
            _bind("GET", f"{_API}/people/{{person_id}}/assignment-hints", "people", "people.driver_roster", "view", "read", None),
            _bind("GET", f"{_API}/people-documents/{{person_id}}", "people", "people.documents", "view", "read", "people_documents"),
            _bind("POST", f"{_API}/people-documents/{{person_id}}", "people", "people.documents", "manage", "write", "people_documents"),
            _bind("POST", f"{_API}/people-documents/{{document_id}}/deactivate", "people", "people.documents", "manage", "write", "people_documents"),
            _bind("POST", f"{_API}/people-documents/{{document_id}}/review", "people", "people.documents", "manage", "write", "people_documents"),
            _bind("POST", f"{_API}/people-documents/{{document_id}}/files", "people", "people.documents", "manage", "write", "people_documents"),
            _bind("GET", f"{_API}/people-documents/{{document_id}}/files", "people", "people.documents", "view", "read", "people_documents"),
            _bind("GET", f"{_API}/people-documents/{{document_id}}/files/{{file_id}}/download", "people", "people.documents", "view", "read", "people_documents"),
        )
    )
    return tuple(rows)


def _index(rows: tuple[RouteBinding, ...]) -> dict[tuple[str, str], RouteBinding]:
    found: dict[tuple[str, str], RouteBinding] = {}
    for row in rows:
        key = (row.method, row.path)
        if key in found:
            raise CatalogError(f"duplicate route binding {row.method} {row.path}")
        spec = CAPABILITIES.get(row.pair) if row.pair else None
        if row.pair and spec is None:
            raise CatalogError(f"missing capability for {row.path}")
        if spec is not None:
            expected = {"admin": "admin", "operational": "write", "read": "read"}[spec.prospective]
            if row.kind != expected:
                raise CatalogError(
                    f"{row.method} {row.path} kind {row.kind} does not match {spec.prospective}"
                )
        elif row.kind not in {
            "self_service",
            "infrastructure",
            "domain_policy_unresolved",
            "not_a_grant",
        }:
            raise CatalogError(f"{row.method} {row.path} needs a capability")
        found[key] = row
    return found


ROUTE_BINDINGS = _index(_rows())


def binding_for(method: str, path: str) -> RouteBinding:
    return ROUTE_BINDINGS[(method.upper(), path)]


# --- Fail-closed route classification (rows 19/20) --------------------------------------------------------------
# With ``casbin_enforcement`` on, the route gate lets a request through only if its exact (METHOD, path) is
#   1. in PUBLIC_ROUTES (needs no sign-in, no tenant; each route keeps whatever checks it does itself),
#   2. in SELF_SERVICE_ROUTES (signed in with a resolved tenant, no capability: acts only on the caller's own data), or
#   3. bound to a capability in ROUTE_BINDINGS (``binding.pair`` set).
# Everything else is denied (403 AUTHZ_FORBIDDEN, reason ``route_not_bound``), including a method that has no binding on a
# path whose other methods are bound, and ``binding.pair is None`` rows that are not listed above (e.g. DELETE
# /loads/{load_id}, kind ``domain_policy_unresolved``). A new route is therefore denied until someone classifies it.
_P = f"{_API}/public"
_A = f"{_API}/auth"

PUBLIC_ROUTES: dict[tuple[str, str], str] = {
    # Infrastructure: probes and the landing page, nothing tenant-specific.
    ("GET", "/healthz"): "liveness probe",
    ("GET", f"{_API}/healthz"): "liveness probe",
    ("GET", f"{_API}/health"): "liveness probe",
    ("GET", "/"): "landing redirect, no data",
    # Sign-in flow: cannot require a session because it creates, refreshes or ends one.
    ("POST", f"{_A}/login"): "sign-in; verifies credentials itself",
    ("POST", f"{_A}/login-step-up/issue"): "sign-in step-up code; verifies the login challenge itself",
    ("POST", f"{_A}/login-step-up/verify"): "sign-in step-up code; verifies the login challenge itself",
    ("POST", f"{_A}/refresh"): "session refresh; verifies the refresh token itself",
    ("POST", f"{_A}/logout"): "clears the caller's own cookies, reads no data",
    ("POST", f"{_A}/forgot-password"): "password reset request, caller has no session",
    ("POST", f"{_A}/reset-password"): "password reset, authorised by the emailed token",
    ("POST", f"{_A}/accept-invite"): "invite acceptance, authorised by the invite token",
    # Platform operator sign-in (the platform console itself is NOT public).
    ("POST", f"{_API}/platform/auth/login"): "platform operator sign-in",
    ("POST", f"{_API}/platform/auth/resend-code"): "platform operator sign-in code",
    ("POST", f"{_API}/platform/auth/verify-code"): "platform operator sign-in code",
    # Public workspace sign-up and intake: visitors have no account yet; each route validates its own signup/intake token.
    ("GET", f"{_P}/tenant/{{slug}}"): "public company lookup for the sign-in page",
    ("GET", f"{_P}/check-slug-availability"): "sign-up form check",
    ("GET", f"{_P}/check-signup-email"): "sign-up form check",
    ("GET", f"{_P}/check-signup-phone"): "sign-up form check",
    ("GET", f"{_P}/catalogue"): "published price list (owner 2026-12-15), no company data",
    ("GET", f"{_P}/signup/draft"): "sign-up draft, signup token",
    ("POST", f"{_P}/signup"): "sign-up",
    ("POST", f"{_P}/verify-otp"): "sign-up code",
    ("POST", f"{_P}/resend-otp"): "sign-up code",
    ("POST", f"{_P}/cancel-signup"): "sign-up draft, signup token",
    ("POST", f"{_P}/company-setup/w9-upload"): "company setup, signed-in workspace owner (checked in the handler)",
    ("GET", f"{_P}/company-setup/document"): "company setup, signed-in workspace owner (checked in the handler)",
    ("GET", f"{_P}/company-setup/prefill"): "company setup, signed-in workspace owner (checked in the handler)",
    ("POST", f"{_P}/company-setup"): "company setup, signed-in workspace owner (checked in the handler)",
    ("GET", f"{_P}/workspace-intake/check-email"): "workspace intake, intake token",
    ("POST", f"{_P}/workspace-intake"): "workspace intake, intake token",
    ("POST", f"{_P}/workspace-intake/consume"): "workspace intake, intake token",
    ("GET", f"{_P}/workspace-intake/session"): "workspace intake, intake token",
    ("POST", f"{_P}/workspace-intake/recover"): "returning owner: emails a verification link, identical answer for every email",
    ("POST", f"{_P}/workspace-intake/recover/companies"): "returning owner, authorised by the emailed signed link",
    ("POST", f"{_P}/workspace-intake/recover/request-reactivation"): "returning owner, authorised by the emailed signed link",
    # Provider webhooks: the caller is Google/Microsoft; each handler verifies the provider signature or client state.
    ("GET", f"{_API}/webhooks/whatsapp"): "Meta webhook verification, verify token checked by the handler",
    ("POST", f"{_API}/webhooks/whatsapp"): "Meta webhook event, app-secret signature checked by the handler",
    ("POST", f"{_API}/webhooks/gmail/pubsub"): "Google Pub/Sub push, verified by the handler",
    ("GET", f"{_API}/webhooks/microsoft-graph"): "Microsoft Graph validation handshake",
    ("POST", f"{_API}/webhooks/microsoft-graph"): "Microsoft Graph notification, verified by client state",
    # Company Email OAuth sending (owner 2026-12-14): the provider redirects the browser here; the signed, expiring state names the company
    # and the administrator who started it (admin role checked at /email/oauth/start). No session is required or used.
    ("GET", f"{_API}/email/oauth/{{provider}}/callback"): "OAuth sign-in return from Google/Microsoft, authorised by the signed state",
    # TEMPORARY dev lab page on Demo (owner instructions 2026-12-08); remove with app/routers/dev_lab.py.
    ("GET", f"{_API}/dev-lab/"): "temporary experiment page, Demo host only, access code checked in the handler",
    ("POST", f"{_API}/dev-lab/enter"): "temporary experiment page, Demo host only, access code checked in the handler",
    ("GET", f"{_API}/dev-lab/file/{{area}}/{{rel:path}}"): "temporary experiment page, Demo host only, access code checked in the handler",
    ("POST", f"{_API}/dev-lab/upload"): "temporary experiment page, Demo host only, access code checked in the handler",
}

# Signed-in, tenant resolved, no capability: the route only reads or changes the caller's own record.
SELF_SERVICE_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", f"{_API}/me"),
        ("PATCH", f"{_API}/me/preferences"),
        # Restricted-company recovery area (owner 2026-12-14): the signed-in company owner reads status / asks support. No capability.
        ("GET", f"{_API}/recovery/status"),
        ("POST", f"{_API}/recovery/request"),
        ("POST", f"{_API}/auth/workspaces"),
        # TEMPORARY scanner review page (owner 2026-12-10); the handler also requires a Demo tenant admin.
        ("GET", f"{_API}/dev-review/"),
        ("GET", f"{_API}/dev-review/{{name}}"),
    }
)

# Starlette routes that are not APIRoute and cannot carry a dependency (the gate does not see them).
NON_API_ROUTES: dict[str, str] = {
    "/openapi.json": "FastAPI schema route",
    "/docs": "FastAPI Swagger UI",
    "/docs/oauth2-redirect": "FastAPI Swagger UI redirect",
    "/redoc": "FastAPI ReDoc",
    "/static": "static files mount",
}
