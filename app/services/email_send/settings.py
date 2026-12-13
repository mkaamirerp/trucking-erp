"""Company Email settings: overview for the admin page, module routing, system templates, test email through the unified service."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

MODULES = (("general", "General"), ("onboarding", "Onboarding"), ("hr", "HR"), ("dispatch", "Dispatch"),
           ("payroll", "Payroll"), ("accounting", "Accounting"), ("management", "Management"))

SYSTEM_TEMPLATES = {
    "mailbox_test": ([{"t": "text", "v": "Test email from your TruckERP company mailbox"}],
                     [{"t": "text", "v": "This message confirms that "}, {"t": "param", "k": "mailbox"},
                      {"t": "text", "v": " can send email from TruckERP.\n\nNo action is needed."}], None),
}


async def ensure_system_template(db: AsyncSession, tenant_id: int, key: str) -> None:
    if (await db.scalar(text("SELECT active_version_id FROM public.email_templates WHERE tenant_id=:t AND template_key=:k"), {"t": tenant_id, "k": key})) is not None:
        return
    subject, body, button = SYSTEM_TEMPLATES[key]
    vid = (await db.execute(text("""INSERT INTO public.email_template_versions (tenant_id, template_key, version, origin, subject_blocks, body_blocks, button_label, created_by_user_id)
        VALUES (:t,:k,1,'system_default',CAST(:s AS jsonb),CAST(:b AS jsonb),:btn,0) RETURNING id"""),
        {"t": tenant_id, "k": key, "s": json.dumps(subject), "b": json.dumps(body), "btn": button})).scalar_one()
    await db.execute(text("UPDATE public.email_template_versions SET state='published', content_sha256=:h, published_at=now(), published_by_user_id=0 WHERE tenant_id=:t AND id=:i"),
                     {"h": hashlib.sha256(json.dumps([subject, body, button]).encode()).hexdigest(), "t": tenant_id, "i": vid})
    await db.execute(text("INSERT INTO public.email_templates (tenant_id, template_key, active_version_id) VALUES (:t,:k,:v) ON CONFLICT (tenant_id, template_key) DO NOTHING"),
                     {"t": tenant_id, "k": key, "v": vid})
    await db.commit()


async def overview(db: AsyncSession, tenant_id: int) -> dict:
    boxes = (await db.execute(text("""SELECT m.id, m.email_address, m.display_name, m.lifecycle, m.is_master,
        k.id AS connection_id, k.health, k.last_error_class, k.last_ok_at,
        a.id AS active_config_id, a.host, a.port, a.security, a.username, a.sender_address, a.verified_at,
        c.id AS candidate_config_id, c.state AS candidate_state, c.test_error_class AS candidate_error
        FROM public.tenant_email_mailboxes m
        LEFT JOIN public.mailbox_connections k ON k.tenant_id=m.tenant_id AND k.mailbox_id=m.id AND k.direction='out' AND k.retired_at IS NULL
        LEFT JOIN public.mailbox_connection_configs a ON a.tenant_id=k.tenant_id AND a.id=k.active_config_id
        LEFT JOIN public.mailbox_connection_configs c ON c.tenant_id=k.tenant_id AND c.id=k.candidate_config_id
        WHERE m.tenant_id=:t AND m.lifecycle <> 'archived' ORDER BY m.is_master DESC, m.email_address"""), {"t": tenant_id})).mappings().all()
    routes = {r[0]: r[1] for r in (await db.execute(text("SELECT module, mailbox_id FROM public.mailbox_module_routes WHERE tenant_id=:t"), {"t": tenant_id})).all()}
    paused = bool(await db.scalar(text("SELECT tenant_mail_paused FROM public.tenant_email_settings WHERE tenant_id=:t"), {"t": tenant_id}))
    out = []
    for b in boxes:
        d = dict(b)
        d["verified_at"] = d["verified_at"].isoformat() if d["verified_at"] else None
        d["last_ok_at"] = d["last_ok_at"].isoformat() if d["last_ok_at"] else None
        d["ready"] = d["lifecycle"] == "active" and d["active_config_id"] is not None
        out.append(d)
    return {"mailboxes": out, "modules": [{"code": c, "label": l} for c, l in MODULES], "routes": routes, "paused": paused}


async def set_route(db: AsyncSession, tenant_id: int, module: str, mailbox_id: int | None, user_id: int) -> None:
    if module not in dict(MODULES):
        raise ValueError("unknown module")
    if mailbox_id is None:
        await db.execute(text("DELETE FROM public.mailbox_module_routes WHERE tenant_id=:t AND module=:m"), {"t": tenant_id, "m": module})
    else:
        ok = await db.scalar(text("SELECT 1 FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:i AND lifecycle='active'"), {"t": tenant_id, "i": mailbox_id})
        if not ok:
            raise ValueError("That mailbox is not active yet.")
        await db.execute(text("""INSERT INTO public.mailbox_module_routes (tenant_id, module, mailbox_id, created_by_user_id) VALUES (:t,:m,:i,:u)
            ON CONFLICT (tenant_id, module) DO UPDATE SET mailbox_id = EXCLUDED.mailbox_id"""), {"t": tenant_id, "m": module, "i": mailbox_id, "u": user_id})
    await db.commit()
