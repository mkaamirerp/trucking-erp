"""Company email sending API (admin): configure and activate a mailbox, see what needs attention, resend, read history.

Tenant comes from the signed-in company only. Passwords are write-only (never in a response, log or audit record). The request
path never talks to a mail server: it records the request; the worker sends. Mounted in app/main.py (2026-12-13). Until migration
em03 is applied to a database (needs separate owner approval) the endpoints answer 500/503 for that company; nothing else is affected."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db, open_tenant_session_by_id
from app.deps.tenant import require_tenant_slug
from app.services.email_send import accounts, dashboard, mailbox_setup as ms, oauth, routing_test as rt, settings as es
from app.services.email_send.requests import SendRequestError, resend_request

router = APIRouter(prefix="/api/v1/email", tags=["email-send"])


def _admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def _actor_id(user: CurrentUser) -> int:
    """The signed-in company user's id (tenant_users.id, bigint). ``user.user.id`` is the login identity and is not this key."""
    tu = user.tenant_user
    if tu is None:
        raise HTTPException(status_code=403, detail="A company user account is required")
    return int(tu.id)


def get_credential_store(tenant_id: int = Depends(require_tenant)):
    return make_credential_store(tenant_id)


def make_credential_store(tenant_id: int):
    """Tenant-scoped AWS SSM SecureString store. Needs SSM_ENV (same variable the platform secrets use). Never the platform secret path."""
    import os
    from app.core.config import settings
    from app.services.email_send.credential_store import SsmCredentialStore
    env = (os.environ.get("EMAIL_SSM_ENV") or os.environ.get("SSM_ENV") or "").strip().lower()
    if not env:
        raise HTTPException(status_code=503, detail="Credential storage is not configured on this server.")
    return SsmCredentialStore.from_settings(tenant_id, env=env, region=settings.aws_region, kms_key_id=os.environ.get("EMAIL_SSM_KMS_KEY_ID") or None)


class DiscoverIn(BaseModel):
    address: str = Field(max_length=320)


class AccountIn(BaseModel):
    """One line of the settings page. ``password`` empty on an edit = keep the stored one. Never returned."""
    email: str = Field(max_length=320)
    password: str = Field(default="", max_length=512)
    host: str = Field(default="", max_length=255)    # empty only when editing an account that is signed in with Google or Microsoft
    port: int = Field(default=587, ge=1, le=65535)
    security: str = Field(default="starttls", pattern="^(starttls|tls)$")
    departments: list[str] = []
    is_master: bool = False


class ResendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=240)
    scope: str = Field(default="all", pattern="^(all|failed_only)$")


def _http(exc: Exception) -> HTTPException:
    code = getattr(exc, "code", "")
    return HTTPException(status_code=404 if code == "not_found" else 409 if code in ("in_flight", "not_latest", "already_sent_use_resend") else 422, detail=str(exc))


@router.post("/discover")
async def discover(body: DiscoverIn, _: CurrentUser = Depends(_admin)):
    try:
        d = ms.discover_provider(body.address)
    except ms.SetupError as e:
        raise _http(e)
    return d.__dict__


@router.post("/accounts", status_code=201)
async def create_account(body: AccountIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                         db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    """Create the master or a department account: real login + a real test message to the account itself, then activate (only if both worked)."""
    return await _save(db, tenant_id, user, store, None, body)


@router.put("/accounts/{mailbox_id}")
async def edit_account(mailbox_id: int, body: AccountIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
                       db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    """Save and test. A failed test leaves the working configuration untouched."""
    return await _save(db, tenant_id, user, store, mailbox_id, body)


async def _save(db, tenant_id, user, store, mailbox_id, body: AccountIn):
    try:
        return await accounts.save_account(db, tenant_id, _actor_id(user), store, mailbox_id=mailbox_id, email=body.email, password=body.password, host=body.host.strip(),
                                           port=body.port, security=body.security, departments=body.departments, is_master=body.is_master)
    except ms.SetupError as e:
        raise _http(e)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/mailboxes/{mailbox_id}/test")
async def test_account(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db), store=Depends(get_credential_store)):
    """The row's Test button: real login and a real test message to the account itself."""
    address = await db.scalar(text("SELECT email_address FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:i AND lifecycle='active'"), {"t": tenant_id, "i": mailbox_id})
    if not address:
        raise HTTPException(status_code=404, detail="Active account not found")
    try:
        ok, err = await ms.retest_active(db, tenant_id, mailbox_id, store, send_to=address)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": ok, "error_class": err}


@router.post("/mailboxes/{mailbox_id}/disable")
async def disable(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await ms.set_enabled(db, tenant_id, mailbox_id, False)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": True}


@router.post("/mailboxes/{mailbox_id}/enable")
async def enable(mailbox_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await ms.set_enabled(db, tenant_id, mailbox_id, True)
    except ms.SetupError as e:
        raise _http(e)
    return {"ok": True}


@router.delete("/mailboxes/{mailbox_id}")
async def remove(mailbox_id: int, confirm: bool = False, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    """Archives the account (history is kept). The page asks the person to confirm first and then calls with confirm=true."""
    try:
        deps = await ms.remove_mailbox(db, tenant_id, mailbox_id, confirm=confirm)
    except ms.SetupError as e:
        raise HTTPException(status_code=404 if e.code == "not_found" else 409, detail=str(e))
    if deps and not confirm:
        raise HTTPException(status_code=409, detail={"message": "Confirm to delete this account.", "departments": deps})
    return {"removed": True, "departments_returned_to_main": deps}


@router.get("/action-required")
async def action_required(module: str | None = None, limit: int = Query(50, ge=1, le=200), tenant_id: int = Depends(require_tenant),
                          _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    return {"counts": await dashboard.counts(db, tenant_id, module=module), "items": await dashboard.action_required(db, tenant_id, module=module, limit=limit),
            "reported_not_received": await dashboard.reported_not_received(db, tenant_id, module=module)}


@router.get("/requests/{request_id}/history")
async def request_history(request_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    h = await dashboard.history(db, tenant_id, request_id)
    if h is None:
        raise HTTPException(status_code=404, detail="Not found")
    return h


@router.post("/requests/{request_id}/resend", status_code=201)
async def resend(request_id: int, body: ResendIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return {"request_id": await resend_request(db, tenant_id=tenant_id, request_id=request_id, reason=body.reason, user_id=_actor_id(user), scope=body.scope)}
    except SendRequestError as e:
        raise _http(e)


# ----------------------------------------------------------------------------------------------------- Test department routing (2026-12-14)
class RoutingTestIn(BaseModel):
    department: str = Field(max_length=24)
    to: str = Field(max_length=320)
    expected_fingerprint: str = Field(max_length=400)     # what the preview showed; a change since then needs a new confirmation


def _rt_http(e: rt.RoutingTestError) -> HTTPException:
    status = {"not_found": 404, "rate_limited": 429, "routing_changed": 409, "cannot_send": 409}.get(e.code, 422)
    return HTTPException(status_code=status, detail={"code": e.code, "message": str(e), **e.extra})


@router.get("/routing-test/departments")
async def routing_test_departments(_: CurrentUser = Depends(_admin)):
    return {"departments": [{"code": c, "label": rt._label(c)} for c in rt.DEPARTMENTS], "limits": {"per_minute": rt.LIMIT_PER_MINUTE, "per_hour": rt.LIMIT_PER_HOUR}}


@router.get("/routing-test/preview")
async def routing_test_preview(department: str, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return (await rt.preview(db, tenant_id, department)).as_dict()
    except rt.RoutingTestError as e:
        raise _rt_http(e)


@router.get("/routing-test/recent")
async def routing_test_recent(tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    return {"items": await rt.recent(db, tenant_id)}


@router.get("/routing-test/{request_id}")
async def routing_test_status(request_id: int, tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return await rt.status(db, tenant_id, request_id)
    except rt.RoutingTestError as e:
        raise _rt_http(e)


@router.post("/routing-test", status_code=201)
async def routing_test_send(body: RoutingTestIn, tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return await rt.send_test(db, tenant_id, _actor_id(user), body.department, body.to, body.expected_fingerprint)
    except rt.RoutingTestError as e:
        raise _rt_http(e)


@router.get("/overview")
async def overview(tenant_id: int = Depends(require_tenant), _: CurrentUser = Depends(_admin), db: AsyncSession = Depends(get_tenant_db)):
    out = await es.overview(db, tenant_id)
    out["oauth"] = oauth.availability()          # which sign-in buttons the page may show
    return out


# ----------------------------------------------------------------------------------------------------- OAuth sending (2026-12-14)
log = logging.getLogger("email_send.oauth")


class OAuthStartIn(BaseModel):
    provider: str = Field(pattern="^(google|microsoft)$")
    email: str = Field(max_length=320)
    departments: list[str] = []
    is_master: bool = False
    mailbox_id: int | None = None


@router.post("/oauth/start")
async def oauth_start(body: OAuthStartIn, tenant_id: int = Depends(require_tenant), slug: str = Depends(require_tenant_slug), user: CurrentUser = Depends(_admin),
                      db: AsyncSession = Depends(get_tenant_db)):
    """Validate the line the person filled in, then return the provider's sign-in address. Nothing is stored until the person comes back signed in."""
    if oauth.app_credentials(body.provider) is None:
        raise HTTPException(status_code=503, detail="Sign-in with this provider is not set up on this server yet. Use a password instead.")
    try:
        email, _ = await accounts.precheck(db, tenant_id, mailbox_id=body.mailbox_id, email=body.email, departments=body.departments, is_master=body.is_master)
    except ms.SetupError as e:
        raise _http(e)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    state = oauth.make_state(tenant_id=tenant_id, slug=slug, user_id=_actor_id(user), provider=body.provider, email=email,
                             departments=body.departments if not body.is_master else [], is_master=body.is_master, mailbox_id=body.mailbox_id)
    return {"url": oauth.authorize_url(body.provider, state, email)}


@router.get("/oauth/{provider}/callback")
async def oauth_callback(provider: str, request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    """The provider sends the browser back here. No session is needed: the signed state names the company and the person who started it
    (an administrator, checked at the start). The company's database is opened only after the state verified."""
    import asyncio
    if provider not in oauth.PROVIDERS:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        st = oauth.read_state(state, provider=provider)
    except oauth.OAuthError as e:
        base = oauth.settings.base_domain or "truckerp.me"
        return RedirectResponse(url=f"https://{base}/?email_oauth_error={e.code}", status_code=302)
    tid, slug = int(st["t"]), str(st["s"])
    def back(**q):
        if q.get("oauth") == "error":
            log.warning("oauth callback ended with error provider=%s tenant_id=%s code=%s", provider, tid, q.get("code"))
        return RedirectResponse(url=oauth.return_url(slug, **q), status_code=302)
    if error or not code:
        return back(oauth="error", code="cancelled" if error in ("access_denied", "consent_required") or not error else "provider_error")
    try:
        tokens = await asyncio.to_thread(oauth.exchange_code, provider, code)
        owned = await asyncio.to_thread(oauth.sign_in_addresses, provider, tokens["access_token"])
    except oauth.OAuthError as e:
        return back(oauth="error", code=e.code)
    if st["e"].lower() not in owned:
        return back(oauth="error", code="wrong_account")
    try:
        store = make_credential_store(tid)
    except HTTPException:
        return back(oauth="error", code="credential_storage_unavailable")
    try:
        async for db in open_tenant_session_by_id(tid):
            r = await accounts.save_oauth_account(db, tid, int(st["u"]), store, provider=provider, refresh_token=tokens["refresh_token"], mailbox_id=st["b"], email=st["e"],
                                                  departments=list(st["d"]), is_master=bool(st["m"]))
            break
    except (ms.SetupError, ValueError) as e:
        return back(oauth="error", code=getattr(e, "code", "invalid"))
    except Exception:
        log.exception("oauth save failed tenant_id=%s provider=%s", tid, provider)       # no token or provider body is ever logged
        return back(oauth="error", code="save_failed")
    if not r["ok"]:
        return back(oauth="error", code=r["error_class"] or "test_failed")
    return back(oauth="ok", email=st["e"], moved=",".join(r["moved"]))
