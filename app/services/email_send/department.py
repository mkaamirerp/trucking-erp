"""One entry point for department business email (owner 2026-12-13): every module queues its message here; the unified
service resolves the sender (requests.resolve_mailbox): the department's account, the master when it has none or it is disabled,
nothing when its account failed or no mailbox is usable. A message with no usable mailbox is stored as ``blocked`` and shows in
Email Action Required; the action that caused it has already completed. The caller's own transaction is never touched (own tenant session)."""
from __future__ import annotations

import uuid

from dataclasses import dataclass

from sqlalchemy import text

from .requests import Recipient, create_request
from .settings import MODULES, ensure_system_template

def open_tenant_session_by_id(tenant_id: int):
    """The company's own database session (lazy import: the platform settings are needed only when a real send is queued)."""
    from app.deps.tenant_db import open_tenant_session_by_id as _open
    return _open(tenant_id)


def _label(module: str) -> str:
    return dict(MODULES).get(module, module)


@dataclass(frozen=True)
class Queued:
    request_id: int
    state: str
    reason: str | None
    module: str = "general"

    @property
    def accepted_for_sending(self) -> bool:
        return self.state != "blocked"

    @property
    def message(self) -> str | None:
        """The notice shown when the email was not sent. The action itself (offer, invite, record) has already completed."""
        if self.accepted_for_sending:
            return None
        d = _label(self.module)
        if self.reason == "account_on_hold":
            return f"{d} email is on hold because its email account failed its last test. Everything else was saved; fix the account in Company Email Settings."
        if self.reason == "tenant_paused":
            return "Company email sending is paused. Everything else was saved; the email was not sent."
        return f"Company email is not set up for {d}. Everything else was saved; the email was not sent. Ask your administrator to set it up in Company Email Settings."


async def queue_department_email(*, tenant_id: int, module: str, template_key: str, to: str, params: dict, event: str, source_type: str,
                                 source_id: object, actor_system: str, actor_user_id: int | None = None, link_url: str | None = None,
                                 subject_person_id: int | None = None, event_unique: str | None = None, required: bool = True) -> Queued:
    """``module`` is the department (hr, onboarding, dispatch, payroll, accounting, management, general). ``event_unique``
    makes each send its own business event (a re-sent invite); leave it out when one event must not be queued twice."""
    if module not in {m for m, _ in MODULES}:
        raise ValueError(f"Unknown email module {module!r}")
    key = f"{event}:{source_id}" + (f":{event_unique}" if event_unique else "")
    full = dict(params)
    if link_url:
        full["link_url"] = link_url
    async for db in open_tenant_session_by_id(int(tenant_id)):
        await ensure_system_template(db, int(tenant_id), template_key)
        rid = await create_request(
            db, tenant_id=int(tenant_id), module=module, business_event_key=key, source_module=module, source_type=source_type,
            source_id=str(source_id), template_key=template_key, params=full, recipients=[Recipient(kind="to", address=to.strip(), person_id=subject_person_id)],
            actor_system=actor_system if actor_user_id is None else None, actor_user_id=actor_user_id, subject_person_id=subject_person_id, required=required)
        row = (await db.execute(text("SELECT state, state_reason FROM public.email_send_requests WHERE tenant_id=:t AND id=:r"),
                                {"t": int(tenant_id), "r": rid})).first()
        return Queued(rid, row[0], row[1], module)
    raise RuntimeError("Company email is not available for this company.")


def unique() -> str:
    return uuid.uuid4().hex[:12]
