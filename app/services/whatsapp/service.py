"""WhatsApp test transport: settings, one test send, and signed webhook events. No business workflow is touched."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets as token_source
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.whatsapp import WhatsAppAccount, WhatsAppMessage

GRAPH = "https://graph.facebook.com"
DEFAULT_API_VERSION = "v23.0"
# A status only moves forward; a late or repeated webhook never moves it back.
_RANK = {"sending": 0, "accepted": 1, "sent": 2, "delivered": 3, "read": 4}


class WhatsAppError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code, self.message = status_code, message


def digits(number: str) -> str:
    return re.sub(r"\D", "", number or "")


async def get_account(db: AsyncSession, tenant_id: int) -> WhatsAppAccount | None:
    return await db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.tenant_id == tenant_id))


async def save_account(db: AsyncSession, tenant_id: int, user_id: int | None, store, *, phone_number_id: str, waba_id: str,
                       test_recipient: str, access_token: str, app_secret: str, api_version: str) -> WhatsAppAccount:
    """Blank token or secret keeps the stored one. The verify token is made here once."""
    phone_number_id, waba_id, recipient = phone_number_id.strip(), waba_id.strip(), digits(test_recipient)
    api_version = api_version.strip() or DEFAULT_API_VERSION
    if not phone_number_id.isdigit() or not waba_id.isdigit():
        raise WhatsAppError(422, "Phone number ID and WhatsApp Business Account ID are numbers only.")
    if not 8 <= len(recipient) <= 15:
        raise WhatsAppError(422, "Enter the test recipient with country code, for example +1 416 555 0100.")
    if not re.fullmatch(r"v\d{1,2}\.\d", api_version):
        raise WhatsAppError(422, "API version looks like v23.0.")
    row = await get_account(db, tenant_id)
    old = store.get(row.secret_name, row.secret_version) if row else {}
    value = {
        "access_token": access_token.strip() or old.get("access_token", ""),
        "app_secret": app_secret.strip() or old.get("app_secret", ""),
        "verify_token": old.get("verify_token") or token_source.token_urlsafe(24),
    }
    if not value["access_token"] or not value["app_secret"]:
        raise WhatsAppError(422, "The access token and the app secret are both needed.")
    name, version = store.save(value)
    previous = row.secret_name if row else None
    if row is None:
        row = WhatsAppAccount(tenant_id=tenant_id)
        db.add(row)
    row.phone_number_id, row.waba_id, row.test_recipient, row.api_version = phone_number_id, waba_id, recipient, api_version
    row.secret_name, row.secret_version, row.updated_by_user_id = name, version, user_id
    row.updated_at = datetime.now(timezone.utc)
    await db.commit()
    if previous:
        store.delete(previous)
    return row


async def _graph(account: WhatsAppAccount, token: str, path: str, payload: dict | None, transport=None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=20, transport=transport) as client:
            r = await client.post(f"{GRAPH}/{account.api_version}/{path}", json=payload, headers={"Authorization": f"Bearer {token}"})
        body = r.json()
    except (httpx.HTTPError, ValueError):
        raise WhatsAppError(502, "Meta could not be reached. Try again.") from None
    if r.status_code >= 400:
        error = body.get("error") or {}
        if error.get("code") == 190:
            raise WhatsAppError(409, "Meta rejected the access token (expired or wrong). Paste a new one.")
        raise WhatsAppError(502, f"Meta refused ({error.get('code')}): {str(error.get('message', ''))[:180]}")
    return body


async def subscribe_app(db: AsyncSession, tenant_id: int, store, transport=None) -> None:
    account = await get_account(db, tenant_id)
    if account is None:
        raise WhatsAppError(409, "Save the connection first.")
    token = store.get(account.secret_name, account.secret_version)["access_token"]
    await _graph(account, token, f"{account.waba_id}/subscribed_apps", None, transport)


async def _hold_statuses(db: AsyncSession, tenant_id: int) -> None:
    """Held (until commit) while a send is waiting for Meta, and taken before statuses are applied: a status that arrives
    before the message id is saved waits for it instead of being dropped."""
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtext("whatsapp_send"), tenant_id)))


async def send_test(db: AsyncSession, tenant_id: int, user_id: int | None, store, transport=None) -> WhatsAppMessage:
    """To the one authorised number only. Free text is allowed only within 24 hours of their last message, else Meta's
    ``hello_world`` template."""
    account = await get_account(db, tenant_id)
    if account is None:
        raise WhatsAppError(409, "Save the connection first.")
    await _hold_statuses(db, tenant_id)  # also makes the double-click check safe
    now = datetime.now(timezone.utc)
    recent = await db.scalar(select(func.count()).select_from(WhatsAppMessage).where(
        WhatsAppMessage.tenant_id == tenant_id, WhatsAppMessage.direction == "out", WhatsAppMessage.occurred_at > now - timedelta(seconds=10)))
    if recent:
        raise WhatsAppError(409, "A test message was just sent. Wait a few seconds.")
    replied = await db.scalar(select(func.max(WhatsAppMessage.occurred_at)).where(
        WhatsAppMessage.tenant_id == tenant_id, WhatsAppMessage.direction == "in", WhatsAppMessage.peer_number == account.test_recipient))
    base = {"messaging_product": "whatsapp", "to": account.test_recipient}
    if replied and replied > now - timedelta(hours=24):
        kind, body = "text", f"[TruckERP TEST] Test message sent from TruckERP on {now:%Y-%m-%d %H:%M} UTC. No action is needed."
        payload = {**base, "type": "text", "text": {"body": body}}
    else:
        kind, body = "template", "Template hello_world (Meta's test message)"
        payload = {**base, "type": "template", "template": {"name": "hello_world", "language": {"code": "en_US"}}}
    token = store.get(account.secret_name, account.secret_version)["access_token"]
    row = WhatsAppMessage(tenant_id=tenant_id, direction="out", peer_number=account.test_recipient, message_type=kind, body=body,
                          status="sending", sent_by_user_id=user_id, occurred_at=now)
    db.add(row)
    await db.commit()  # the record exists before Meta is asked, whatever happens next
    await _hold_statuses(db, tenant_id)
    try:
        answer = await _graph(account, token, f"{account.phone_number_id}/messages", payload, transport)
        row.provider_message_id, row.status = str(answer["messages"][0]["id"]), "accepted"
    except (WhatsAppError, KeyError, IndexError, TypeError) as exc:
        row.status, row.error = "failed", getattr(exc, "message", "Unexpected answer from Meta.")[:255]
        await db.commit()
        raise WhatsAppError(getattr(exc, "status_code", 502), row.error) from None
    await db.commit()
    return row


def signature_is_valid(app_secret: str, raw_body: bytes, header: str | None) -> bool:
    expected = "sha256=" + hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return bool(app_secret) and hmac.compare_digest(expected.encode(), (header or "").encode())


def _when(value) -> datetime:
    try:
        return datetime.fromtimestamp(int(value), timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return datetime.now(timezone.utc)


async def record_events(db: AsyncSession, account: WhatsAppAccount, payload: dict) -> dict:
    """Store replies and statuses of an ALREADY signature-checked event. Anything for another account, number or sender is
    ignored; a repeated delivery changes nothing."""
    tenant_id, counts = account.tenant_id, {"received": 0, "updated": 0, "ignored": 0}
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            if (str(entry.get("id")) != account.waba_id or change.get("field") != "messages"
                    or str((value.get("metadata") or {}).get("phone_number_id")) != account.phone_number_id):
                counts["ignored"] += 1
                continue
            for message in value.get("messages") or []:
                if digits(message.get("from")) != account.test_recipient or not message.get("id"):
                    counts["ignored"] += 1
                    continue
                kind = str(message.get("type") or "unknown")[:20]
                text = (message.get("text") or {}).get("body") or (message.get("button") or {}).get("text")
                added = await db.execute(insert(WhatsAppMessage).values(
                    tenant_id=tenant_id, direction="in", peer_number=account.test_recipient, message_type=kind,
                    body=str(text)[:4096] if text else None, provider_message_id=str(message["id"])[:255], status="received",
                    occurred_at=_when(message.get("timestamp")),
                ).on_conflict_do_nothing(constraint="uq_whatsapp_messages_provider_id"))
                counts["received" if added.rowcount else "ignored"] += 1
            if value.get("statuses"):
                await _hold_statuses(db, tenant_id)
            for status in value.get("statuses") or []:
                row = await db.scalar(select(WhatsAppMessage).where(
                    WhatsAppMessage.tenant_id == tenant_id, WhatsAppMessage.direction == "out",
                    WhatsAppMessage.provider_message_id == str(status.get("id"))).with_for_update())
                new = str(status.get("status"))
                moves = row is not None and (
                    (new in _RANK and _RANK[new] > _RANK.get(row.status, 0) and row.status != "failed")
                    or (new == "failed" and row.status in ("accepted", "sent")))
                if not moves:
                    counts["ignored"] += 1
                    continue
                row.status, row.status_at = new, _when(status.get("timestamp"))
                if new == "failed":
                    error = (status.get("errors") or [{}])[0]
                    row.error = f"{error.get('code')}: {error.get('title', '')}"[:255]
                counts["updated"] += 1
    await db.commit()
    return counts


async def history(db: AsyncSession, tenant_id: int, limit: int = 50) -> list[dict]:
    rows = (await db.scalars(select(WhatsAppMessage).where(WhatsAppMessage.tenant_id == tenant_id)
                             .order_by(WhatsAppMessage.occurred_at.desc(), WhatsAppMessage.id.desc()).limit(limit))).all()
    return [{"id": r.id, "direction": r.direction, "number": r.peer_number, "type": r.message_type, "body": r.body,
             "status": r.status, "error": r.error, "at": r.occurred_at, "status_at": r.status_at} for r in rows]
