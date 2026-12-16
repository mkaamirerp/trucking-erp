"""WhatsApp test transport routes. Test companies only (Demo). Admin routes manage it; the webhook is called by Meta and
trusts nothing without the right verify token (GET) or a valid signature (POST). The company comes from the web address."""

from __future__ import annotations

import hmac
import json
import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.services.whatsapp import service
from app.services.whatsapp.secrets import SecretStoreError, make_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["whatsapp-test"])
WEBHOOK_PATH = "/api/v1/webhooks/whatsapp"


def _test_company(tenant_slug: str = Depends(require_tenant_slug)) -> str:
    allowed = {s.strip() for s in os.environ.get("WHATSAPP_TEST_TENANTS", "demo").split(",")}
    if tenant_slug not in allowed:
        raise HTTPException(status_code=404, detail="Not found")
    return tenant_slug


def _admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def get_store(tenant_id: int = Depends(require_tenant)):
    try:
        return make_store(tenant_id)
    except SecretStoreError:
        raise HTTPException(status_code=503, detail="Credential storage is not configured on this server.") from None


def _fail(exc: Exception) -> HTTPException:
    if isinstance(exc, service.WhatsAppError):
        return HTTPException(status_code=exc.status_code, detail=exc.message)
    logger.warning("whatsapp_secret_store_failed error=%s", exc)
    return HTTPException(status_code=503, detail=f"The credential store refused ({exc}).")


class ConnectionIn(BaseModel):
    phone_number_id: str = Field(max_length=32)
    waba_id: str = Field(max_length=32)
    test_recipient: str = Field(max_length=24)
    access_token: str = Field(default="", max_length=1024)
    app_secret: str = Field(default="", max_length=128)
    api_version: str = Field(default="", max_length=8)


def _view(account, slug: str, store) -> dict:
    """Never the access token or app secret. The verify token is shown because it has to be pasted into Meta."""
    base = {"webhook_url": f"https://{slug}.{os.environ.get('BASE_DOMAIN', 'truckerp.me')}{WEBHOOK_PATH}"}
    if account is None:
        return {**base, "configured": False}
    return {**base, "configured": True, "phone_number_id": account.phone_number_id, "waba_id": account.waba_id,
            "test_recipient": account.test_recipient, "api_version": account.api_version,
            "webhook_verified_at": account.webhook_verified_at,
            "verify_token": store.get(account.secret_name, account.secret_version).get("verify_token")}


@router.get("/whatsapp-test/connection")
async def read_connection(slug: str = Depends(_test_company), tenant_id: int = Depends(require_tenant), _u=Depends(_admin),
                          store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    try:
        return _view(await service.get_account(db, tenant_id), slug, store)
    except SecretStoreError as exc:
        raise _fail(exc) from None


@router.put("/whatsapp-test/connection")
async def write_connection(body: ConnectionIn, slug: str = Depends(_test_company), tenant_id: int = Depends(require_tenant),
                           user: CurrentUser = Depends(_admin), store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    try:
        row = await service.save_account(db, tenant_id, int(user.tenant_user.id) if user.tenant_user else None, store, **body.model_dump())
        return _view(row, slug, store)
    except (service.WhatsAppError, SecretStoreError) as exc:
        raise _fail(exc) from None


@router.post("/whatsapp-test/subscribe", status_code=204)
async def subscribe(_s=Depends(_test_company), tenant_id: int = Depends(require_tenant), _u=Depends(_admin),
                    store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    try:
        await service.subscribe_app(db, tenant_id, store)
    except (service.WhatsAppError, SecretStoreError) as exc:
        raise _fail(exc) from None
    return Response(status_code=204)


@router.post("/whatsapp-test/send", status_code=201)
async def send(_s=Depends(_test_company), tenant_id: int = Depends(require_tenant), user: CurrentUser = Depends(_admin),
               store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    try:
        row = await service.send_test(db, tenant_id, int(user.tenant_user.id) if user.tenant_user else None, store)
    except (service.WhatsAppError, SecretStoreError) as exc:
        raise _fail(exc) from None
    return {"id": row.id, "status": row.status}


@router.get("/whatsapp-test/messages")
async def messages(_s=Depends(_test_company), tenant_id: int = Depends(require_tenant), _u=Depends(_admin),
                   db: AsyncSession = Depends(get_tenant_db)):
    return await service.history(db, tenant_id)


async def _connected(db: AsyncSession, tenant_id: int, store):
    account = await service.get_account(db, tenant_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        return account, store.get(account.secret_name, account.secret_version)
    except SecretStoreError as exc:
        logger.warning("whatsapp_secret_read_failed tenant_id=%s error=%s", tenant_id, exc)
        raise HTTPException(status_code=503, detail="Temporarily unavailable") from None  # Meta retries


@router.get("/webhooks/whatsapp")
async def verify_webhook(request: Request, _s=Depends(_test_company), tenant_id: int = Depends(require_tenant),
                         store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    account, secret = await _connected(db, tenant_id, store)
    q = request.query_params
    given = (q.get("hub.verify_token") or "").encode()
    if q.get("hub.mode") != "subscribe" or not hmac.compare_digest(given, secret["verify_token"].encode()):
        raise HTTPException(status_code=403, detail="Verification failed")
    account.webhook_verified_at = datetime.now(timezone.utc)
    await db.commit()
    return PlainTextResponse(q.get("hub.challenge") or "")


@router.post("/webhooks/whatsapp")
async def receive_webhook(request: Request, _s=Depends(_test_company), tenant_id: int = Depends(require_tenant),
                          store=Depends(get_store), db: AsyncSession = Depends(get_tenant_db)):
    account, secret = await _connected(db, tenant_id, store)
    raw = await request.body()
    if not service.signature_is_valid(secret["app_secret"], raw, request.headers.get("x-hub-signature-256")):
        logger.warning("whatsapp_webhook_bad_signature tenant_id=%s", tenant_id)
        raise HTTPException(status_code=403, detail="Bad signature")
    try:
        payload = json.loads(raw)
        counts = await service.record_events(db, account, payload)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=400, detail="Unreadable event") from None
    logger.info("whatsapp_webhook tenant_id=%s received=%s updated=%s ignored=%s", tenant_id, counts["received"], counts["updated"], counts["ignored"])
    return {"ok": True}
