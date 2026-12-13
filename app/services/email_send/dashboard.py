"""Action Required dashboard (TR-09). One predicate decides what is outstanding; it is stateless, so the same answer comes back
on any session, device or day:

    is_latest AND required AND (state <> 'accepted' OR required_outstanding > 0)

Queued, sending, deferred, partial, rejected, uncertain, blocked, exhausted all satisfy it. The only ways off the list are a fully
accepted request, a cancel by a person, or a resend (the new latest request takes the place of the old row).
Accepted requests that a person reported "not received" are a separate list. Keyset pagination on (created_at DESC, id DESC)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

PREDICATE = "r.is_latest AND r.required AND (r.state <> 'accepted' OR r.required_outstanding > 0) AND r.state <> 'cancelled'"

_COLS = """r.id, r.business_event_key, r.module, r.source_type, r.source_id, r.template_key, r.state, r.state_reason, r.required_outstanding,
    r.resend_seq, r.attempt_count, r.created_at, r.finished_at, r.next_attempt_at, r.sender_address, r.mailbox_id,
    (SELECT json_agg(json_build_object('kind', x.kind, 'address', x.address, 'outcome', x.outcome, 'required', x.required, 'code', x.provider_code) ORDER BY x.id)
       FROM public.email_send_recipients x WHERE x.tenant_id=r.tenant_id AND x.request_id=r.id) AS recipients,
    (SELECT a.error_class FROM public.email_send_attempts a WHERE a.tenant_id=r.tenant_id AND a.request_id=r.id ORDER BY a.attempt_no DESC LIMIT 1) AS last_error"""


def _plain(row) -> dict:
    d = dict(row)
    for k, v in list(d.items()):
        if isinstance(v, datetime):
            d[k] = v.isoformat()
    return d


async def action_required(db: AsyncSession, tenant_id: int, *, module: str | None = None, limit: int = 50,
                          after: tuple[datetime, int] | None = None) -> list[dict]:
    rows = (await db.execute(text(f"""SELECT {_COLS} FROM public.email_send_requests r
        WHERE r.tenant_id=:t AND {PREDICATE} AND (CAST(:m AS text) IS NULL OR r.module=:m)
          AND (CAST(:ca AS timestamptz) IS NULL OR (r.created_at, r.id) < (CAST(:ca AS timestamptz), CAST(:ci AS bigint)))
        ORDER BY r.created_at DESC, r.id DESC LIMIT :n"""),
        {"t": tenant_id, "m": module, "ca": after[0] if after else None, "ci": after[1] if after else None, "n": limit})).mappings().all()
    return [_plain(r) for r in rows]


async def reported_not_received(db: AsyncSession, tenant_id: int, *, module: str | None = None, limit: int = 50) -> list[dict]:
    rows = (await db.execute(text(f"""SELECT {_COLS} FROM public.email_send_requests r
        WHERE r.tenant_id=:t AND r.is_latest AND r.required AND r.state='accepted' AND r.required_outstanding=0 AND (CAST(:m AS text) IS NULL OR r.module=:m)
          AND EXISTS (SELECT 1 FROM public.email_delivery_reports d WHERE d.tenant_id=r.tenant_id AND d.request_id=r.id)
        ORDER BY r.created_at DESC, r.id DESC LIMIT :n"""), {"t": tenant_id, "m": module, "n": limit})).mappings().all()
    return [_plain(r) for r in rows]


async def counts(db: AsyncSession, tenant_id: int, *, module: str | None = None) -> dict:
    r = (await db.execute(text(f"""SELECT count(*) AS total,
        count(*) FILTER (WHERE r.state='queued') AS queued, count(*) FILTER (WHERE r.state='sending') AS sending,
        count(*) FILTER (WHERE r.state='deferred') AS deferred, count(*) FILTER (WHERE r.state IN ('rejected','exhausted')) AS failed,
        count(*) FILTER (WHERE r.state IN ('partial') OR (r.state='accepted' AND r.required_outstanding>0)) AS partial,
        count(*) FILTER (WHERE r.state='uncertain') AS uncertain, count(*) FILTER (WHERE r.state='blocked') AS blocked
        FROM public.email_send_requests r WHERE r.tenant_id=:t AND {PREDICATE} AND (CAST(:m AS text) IS NULL OR r.module=:m)"""), {"t": tenant_id, "m": module})).mappings().one()
    return {k: int(v) for k, v in r.items()}


async def history(db: AsyncSession, tenant_id: int, request_id: int) -> dict | None:
    """Everything that happened to one business event: every request (resends), recipients with outcomes, attempts with the exact config used."""
    key = (await db.execute(text("SELECT business_event_key FROM public.email_send_requests WHERE tenant_id=:t AND id=:i"), {"t": tenant_id, "i": request_id})).scalar()
    if key is None:
        return None
    reqs = (await db.execute(text(f"""SELECT {_COLS} FROM public.email_send_requests r WHERE r.tenant_id=:t AND r.business_event_key=:k ORDER BY r.resend_seq"""),
                             {"t": tenant_id, "k": key})).mappings().all()
    out = []
    for r in reqs:
        atts = (await db.execute(text("""SELECT a.attempt_no, a.fence, a.phase, a.outcome, a.error_class, a.provider_code, a.header_message_id, a.started_at, a.handed_over_at,
            a.finished_at, a.connection_config_id, g.host, g.port, g.security, g.sender_address, a.credential_generation_id
            FROM public.email_send_attempts a JOIN public.mailbox_connection_configs g ON g.tenant_id=a.tenant_id AND g.id=a.connection_config_id
            WHERE a.tenant_id=:t AND a.request_id=:r ORDER BY a.attempt_no"""), {"t": tenant_id, "r": r["id"]})).mappings().all()
        d = _plain(r)
        d["attempts"] = [_plain(a) for a in atts]
        out.append(d)
    return {"business_event_key": key, "requests": out}
