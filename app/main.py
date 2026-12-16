import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import (
    enforce_jwt_secret_policy,
    enforce_storage_provider_policy,
    enforce_test_bypass_auth_policy,
    settings,
)
from app.routers.health import router as health_router
from app.services.text_normalize import TextNormalizeError
from app.routers.people_roster import router as people_roster_router
from app.routers.people_directory import router as people_directory_router
from app.routers.person_assignment_hints import router as person_assignment_hints_router
from app.routers.people_account import router as people_account_router
from app.routers.person_phones import router as person_phones_router
from app.routers.people_documents import router as people_documents_router
from app.routers.people_documents import upload_public_router as people_document_upload_public_router
from app.routers.application_onboarding_admin import router as application_onboarding_admin_router
from app.routers.application_onboarding import router as application_onboarding_router
from app.routers.offers import router as offers_router
from app.routers.public_signup import router as public_signup_router
from app.routers.workspace_intake import router as workspace_intake_router
from app.routers.platform_extraction_learning import router as platform_extraction_learning_router
from app.routers.platform_global_booking_brokers import router as platform_global_booking_brokers_router
from app.routers.platform_tenants import router as platform_tenants_router
from app.routers.platform_billing import public_router as public_catalogue_router, router as platform_billing_router
from app.routers.platform_manual_billing import router as platform_manual_billing_router
from app.routers.platform_admin_auth import router as platform_admin_auth_router
from app.routers.platform_diagnostics import router as platform_diagnostics_router
from app.routers.platform_testing import router as platform_testing_router
from app.routers.meta import router as meta_router
from app.routers.me import router as me_router
from app.routers.recovery import router as recovery_router
from app.routers.auth import router as auth_router
from app.routers.brokers import router as brokers_router
from app.routers.customs_brokers import router as customs_brokers_router
from app.routers.loads import router as loads_router
from app.routers.load_workspace_drafts import router as load_workspace_drafts_router
from app.routers.terminals import router as terminals_router
from app.routers.trips import router as trips_router
from app.routers.future_movement_plans import router as future_movement_plans_router
from app.routers.audit_events import router as audit_events_router
from app.routers.dispatch import router as dispatch_router
from app.routers.trucks import router as trucks_router
from app.routers.trailers import router as trailers_router
from app.routers.dashboard import router as dashboard_router
from app.routers.rbac_admin import router as rbac_admin_router
from app.routers.tenant_admin import router as tenant_admin_router
from app.routers.dispatch_numbering_admin import router as dispatch_numbering_admin_router
from app.routers.admin_email_config import router as admin_email_config_router
from app.routers.admin_company_email import router as admin_company_email_router
from app.routers.email_send import router as email_send_router
from app.routers.fuel import router as fuel_router
from app.routers.tolls import router as tolls_router
from app.routers.pay import router as pay_router
from app.routers.email_threads import router as email_threads_router
from app.routers.gmail_pubsub import router as gmail_pubsub_router
from app.routers.microsoft_graph_webhook import router as microsoft_graph_webhook_router
from app.routers.whatsapp import router as whatsapp_router
from app.middleware.tenant_context import (
    AccessLogTokenRedactionFilter,
    TenantContextMiddleware,
    redact_tokens_for_log,
    tenant_middleware_allow_paths,
)

def _guard_environment_from_ssm_secrets() -> None:
    """
    start_api_with_ssm.sh merges SSM into /run/secrets/truckerp.env; uvicorn loads it via --env-file.
    For SSM_ENV=prod, ENVIRONMENT must be present and non-empty (fail-closed; also enforced in start script).
    """
    if (os.environ.get("SSM_ENV") or "").strip().lower() != "prod":
        return
    if (os.environ.get("ENVIRONMENT") or "").strip():
        return
    raise RuntimeError(
        "ENVIRONMENT is missing or empty after loading SSM secrets "
        "(scripts/start_api_with_ssm.sh → /run/secrets/truckerp.env). "
        "Set /truckerp/prod/platform/ENVIRONMENT (e.g. production) in AWS SSM, redeploy secrets, "
        "then restart the API."
    )


def _startup_banner() -> None:
    parsed = urlparse(settings.database_url)
    platform_host = parsed.hostname or "(no hostname)"
    env = getattr(settings, "environment", "?")
    base = getattr(settings, "base_domain", "?")
    logger.info(
        "TruckERP starting | Environment: %s | Platform DB: %s | Tenant routing: enabled | Base domain: %s",
        env,
        platform_host,
        base,
    )


app = FastAPI(title=settings.app_name, version="0.1.0")


@app.exception_handler(TextNormalizeError)
async def _text_normalize_error(request: Request, exc: TextNormalizeError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc), "field": exc.field})

logging.getLogger("uvicorn.access").addFilter(AccessLogTokenRedactionFilter())
logger = logging.getLogger("trucking_erp")


@app.on_event("startup")
def _log_startup():
    enforce_jwt_secret_policy()
    enforce_storage_provider_policy()
    enforce_test_bypass_auth_policy()
    _guard_environment_from_ssm_secrets()
    _startup_banner()
    _sec = (getattr(settings, "turnstile_secret_key", None) or "").strip()
    _site = (getattr(settings, "turnstile_site_key", None) or "").strip()
    if _sec and not _site:
        logger.warning(
            "Turnstile: TURNSTILE_SECRET_KEY is set but TURNSTILE_SITE_KEY is empty. "
            "Browsers read the public key from GET /api/v1/public/tenant/{slug} — configure TURNSTILE_SITE_KEY on the API."
        )
    if _site and not _sec:
        logger.warning(
            "Turnstile: TURNSTILE_SITE_KEY is set but TURNSTILE_SECRET_KEY is empty; login will not arm Turnstile."
        )


@app.on_event("startup")
async def _start_domain_event_dispatcher() -> None:
    from app.services.domain_event_delivery import get_domain_event_dispatcher

    await get_domain_event_dispatcher().start()


_platform_cleanup_task = None


@app.on_event("startup")
async def _start_platform_cleanup() -> None:
    import asyncio

    from app.services.platform_cleanup import platform_cleanup_loop

    global _platform_cleanup_task
    _platform_cleanup_task = asyncio.create_task(platform_cleanup_loop())


_billing_job_task = None


@app.on_event("startup")
async def _start_billing_job() -> None:
    import asyncio

    from app.services.billing_job import billing_job_loop

    global _billing_job_task
    _billing_job_task = asyncio.create_task(billing_job_loop())


@app.on_event("shutdown")
async def _stop_billing_job() -> None:
    if _billing_job_task is not None:
        _billing_job_task.cancel()


@app.on_event("shutdown")
async def _stop_platform_cleanup() -> None:
    if _platform_cleanup_task is not None:
        _platform_cleanup_task.cancel()


@app.on_event("shutdown")
async def _stop_domain_event_dispatcher() -> None:
    from app.services.domain_event_delivery import get_domain_event_dispatcher

    await get_domain_event_dispatcher().stop()


app.add_middleware(
    TenantContextMiddleware,
    allow_paths=tenant_middleware_allow_paths(),
)

# API routers
app.include_router(health_router, prefix="/api/v1")
from app.routers.dev_lab import router as dev_lab_router  # noqa: E402  TEMPORARY (2026-12-08)
app.include_router(dev_lab_router)
from app.routers.dev_review import router as dev_review_router  # noqa: E402  TEMPORARY (2026-12-10)
app.include_router(dev_review_router)
app.include_router(public_signup_router)
app.include_router(workspace_intake_router, prefix="/api/v1/public")
app.include_router(platform_tenants_router)
app.include_router(platform_billing_router)
app.include_router(platform_manual_billing_router)
app.include_router(public_catalogue_router)
app.include_router(platform_admin_auth_router)
app.include_router(platform_extraction_learning_router)
app.include_router(platform_global_booking_brokers_router)
app.include_router(platform_diagnostics_router)
app.include_router(platform_testing_router)
app.include_router(people_roster_router, prefix="/api/v1")
app.include_router(people_account_router)
app.include_router(people_directory_router)
app.include_router(person_assignment_hints_router, prefix="/api/v1")
app.include_router(person_phones_router, prefix="/api/v1")
app.include_router(people_documents_router, prefix="/api/v1")
app.include_router(people_document_upload_public_router)
app.include_router(application_onboarding_admin_router)
app.include_router(application_onboarding_router)
app.include_router(offers_router)
app.include_router(meta_router)
app.include_router(me_router)
app.include_router(recovery_router)
app.include_router(auth_router)
app.include_router(brokers_router, prefix="/api/v1")
app.include_router(customs_brokers_router, prefix="/api/v1")
app.include_router(loads_router, prefix="/api/v1")
app.include_router(load_workspace_drafts_router, prefix="/api/v1")
app.include_router(terminals_router, prefix="/api/v1")
app.include_router(trips_router, prefix="/api/v1")
app.include_router(future_movement_plans_router, prefix="/api/v1")
app.include_router(audit_events_router, prefix="/api/v1")
app.include_router(dispatch_router, prefix="/api/v1")
app.include_router(trucks_router, prefix="/api/v1")
app.include_router(trailers_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(tenant_admin_router)
app.include_router(rbac_admin_router)
app.include_router(dispatch_numbering_admin_router)
app.include_router(admin_email_config_router)
app.include_router(admin_company_email_router)
app.include_router(email_send_router)
app.include_router(whatsapp_router)
app.include_router(fuel_router, prefix="/api/v1")
app.include_router(tolls_router, prefix="/api/v1")
app.include_router(pay_router, prefix="/api/v1")
app.include_router(email_threads_router, prefix="/api/v1")
app.include_router(gmail_pubsub_router, prefix="/api/v1")
app.include_router(microsoft_graph_webhook_router, prefix="/api/v1")

# Static assets and dashboard UI (reference layout: sidebar, KPIs, drivers, loads, alerts, chat)
_static_dir = Path(__file__).resolve().parent / "static"
if _static_dir.is_dir():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")
_dashboard_html = Path(__file__).resolve().parent / "static" / "dashboard" / "index.html"


@app.get("/dashboard", include_in_schema=False)
def serve_dashboard():
    """Serve the dispatch dashboard UI (sidebar, KPIs, drivers, loads). Requires auth + tenant cookie."""
    if _dashboard_html.is_file():
        return FileResponse(_dashboard_html, media_type="text/html")
    return JSONResponse(status_code=404, content={"detail": "Dashboard UI not found"})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_exception path=%s method=%s", redact_tokens_for_log(request.url.path), request.method)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Optional: keep old root so bookmarks don't break
@app.get("/", include_in_schema=False)
def root():
    return {"status": "ok"}


@app.get("/healthz", include_in_schema=False)
async def healthz():
    return {"status": "ok", "service": "trucking-erp-api"}


@app.get("/api/v1/healthz", include_in_schema=False)
async def healthz_v1():
    return {"status": "ok", "service": "trucking-erp-api"}


# One Casbin gate on every route that has a capability binding (rows 19/20). No-op while casbin_enforcement is off.
from app.authz.route_gate import attach_route_gate  # noqa: E402

attach_route_gate(app)
