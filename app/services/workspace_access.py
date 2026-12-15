"""How a company may be used right now, from Platform data only (owner approval 2026-12-14).

One classification feeds three places so they can never disagree: the tenant gate (backend enforcement for every request), the
sign-in route (who may authenticate in a restricted company) and the returning-owner screen (general status, never details).

Modes
  full                 ACTIVE company, subscription not cancelled: normal access.
  setup                company database exists but the company is not ACTIVE yet (PENDING*, PROVISIONING): company setup only.
  suspended            tenant SUSPENDED: recovery area only.
  closed               subscription CANCELLED while the tenant row is still ACTIVE: reactivation request only.
  payment_overdue      paid plan whose covered date plus grace has passed (pf07 manual billing), no internal grant: payment request only.
  trial_ended          unpaid trial and its grace period are over (subscription_state.TRIAL_ENDED_STATUS), no internal grant: plan request only.
  provisioning         no database yet, setup started minutes ago: nobody can sign in yet; wait.
  provisioning_failed  database creation failed or stalled: nobody can sign in; support resolves (retry needs the owner's password,
                       which is never stored before the code step, so an automatic retry is not safe).
  abandoned            a company row without a database and no recent setup: support resolves; a new signup is not started for it.

Restricted modes authenticate ONLY the company owner (the owner profile email) and only the recovery paths below are served."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.models.platform import SubscriptionStatus, TenantDBStatus, TenantStatus

PROVISIONING_GRACE = timedelta(minutes=15)
RESTRICTED_MODES = frozenset({"setup", "suspended", "closed", "trial_ended", "payment_overdue"})
NO_DATABASE_MODES = frozenset({"provisioning", "provisioning_failed", "abandoned"})

COMMON_PATHS = ("/api/v1/auth/", "/api/v1/me", "/api/v1/recovery/")
MODE_PATHS: dict[str, tuple[str, ...]] = {
    "suspended": (),
    "closed": (),
    "trial_ended": (),
    "payment_overdue": (),
    # company setup and its required configuration (company profile, optional Company Email step)
    "setup": ("/api/v1/tenant-admin/company-profile", "/api/v1/email/", "/api/v1/admin/company-email/"),
}


@dataclass(frozen=True)
class Access:
    mode: str
    general_status: str          # the only status word shown before sign-in
    authenticates: bool          # can anyone sign in to this company's own database right now
    restricted: bool
    message: str                 # guidance without any private detail


def _age(tenant, now: datetime) -> timedelta:
    ts = getattr(tenant, "updated_at", None) or getattr(tenant, "created_at", None)
    if ts is None:
        return PROVISIONING_GRACE + timedelta(seconds=1)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return now - ts


def classify(tenant, subscription_status: str | None, now: datetime | None = None) -> Access:
    now = now or datetime.now(timezone.utc)
    status = (getattr(tenant, "status", "") or "").upper()
    db = (getattr(tenant, "db_status", "") or "").upper()
    if db == TenantDBStatus.READY.value:
        if status == TenantStatus.SUSPENDED.value:
            return Access("suspended", "Suspended", True, True, "This company is suspended. Sign in to see how to restore access.")
        if subscription_status == SubscriptionStatus.CANCELLED.value:
            return Access("closed", "Closed", True, True, "This company account is closed. Sign in to request reactivation.")
        if subscription_status == "TRIAL_ENDED" and status == TenantStatus.ACTIVE.value:
            return Access("trial_ended", "Trial ended", True, True,
                          "The free trial for this company has ended. Sign in to ask about a plan; your data is kept.")
        if subscription_status == "PAYMENT_OVERDUE" and status == TenantStatus.ACTIVE.value:
            return Access("payment_overdue", "Payment overdue", True, True,
                          "A payment for this company is overdue. Sign in to see how to restore access; your data is kept.")
        if status == TenantStatus.ACTIVE.value:
            return Access("full", "Active", True, False, "")
        if status in (TenantStatus.PENDING.value, TenantStatus.PENDING_SETUP.value, TenantStatus.PROVISIONING.value):
            return Access("setup", "Setup incomplete", True, True, "Setup for this company was not finished. Sign in to continue.")
        return Access("suspended", "Needs attention", True, True, "This company needs attention. Sign in to see how to restore access.")
    recent = _age(tenant, now) < PROVISIONING_GRACE
    if db == "PROVISIONING" and recent:
        return Access("provisioning", "Being set up", False, False, "This company is still being set up. Try again in a few minutes.")
    if db == "ERROR" or db == "PROVISIONING":
        return Access("provisioning_failed", "Setup needs attention", False, False,
                      "Setting up this company did not finish. Contact TruckERP support and we will finish it for you; you do not need to sign up again.")
    if status in (TenantStatus.PROVISIONING.value, TenantStatus.PENDING_SETUP.value, TenantStatus.PENDING.value) and recent:
        return Access("provisioning", "Being set up", False, False, "This company is still being set up. Try again in a few minutes.")
    return Access("abandoned", "Setup not finished", False, False,
                  "Setup for this company was never finished. Contact TruckERP support and we will finish it for you; you do not need to sign up again.")


def path_allowed(mode: str, path: str) -> bool:
    """Backend allowlist for a restricted company; the frontend is not trusted to stay on these pages."""
    p = path.rstrip("/") or "/"
    if p == "/api/v1/auth/workspaces":   # creating another company is never a recovery action (owner 2026-12-15)
        return False
    allowed = COMMON_PATHS + MODE_PATHS.get(mode, ())
    return any(p == a.rstrip("/") or p.startswith(a if a.endswith("/") else a + "/") for a in allowed)
