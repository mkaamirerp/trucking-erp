"""Company Email settings: overview for the admin page, module routing, system templates, test email through the unified service."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Selectable sending departments (owner 2026-12-13). Onboarding is a process inside HR, not an email identity: it is no longer selectable,
# but an assignment that already exists is kept, shown as ``legacy_assignments`` and never silently discarded.
MODULES = (("general", "General"), ("hr", "HR"), ("dispatch", "Dispatch"),
           ("payroll", "Payroll"), ("accounting", "Accounting"), ("management", "Management"))

def _t(v): return {"t": "text", "v": v}
def _p(k): return {"t": "param", "k": k}


SYSTEM_TEMPLATES = {
    "mailbox_test": ([_t("Test email from your TruckERP company mailbox")],
                     [_t("This message confirms that "), _p("mailbox"), _t(" can send email from TruckERP.\n\nNo action is needed.")], None),
    "employment_offer": ([_t("Your offer from "), _p("company")],
                         [_t("Hi "), _p("employee_name"), _t(",\n\n"), _p("company"), _t(" has sent you an employment offer. Open the link below to read the agreement and sign it.\n\nThe offer is valid until "),
                          _p("expires"), _t(".\n\nIf you didn't expect this email, you can ignore it.")], "Review and sign offer"),
    "compensation_rate_notice": ([_t("Your compensation rate has been updated")],
                                 [_t("Hi "), _p("first_name"), _t(",\n\nPlease be advised that your compensation rate has been updated.\n\nPrevious rate: "), _p("previous_rate"),
                                  _t("\nNew rate: "), _p("new_rate"), _t("\nEffective date: "), _p("effective_date"),
                                  _t("\n\nYour new rate will automatically apply to eligible work performed from the effective date.\n\nThank you.")], None),
    "onboarding_invite": ([_t("Your onboarding link")],
                          [_t("Hi,\n\nYou've been invited to complete onboarding. Open the link below to get started.\n\nIf you didn't expect this email, you can ignore it.")], "Start onboarding"),
    "dl_capture_link": ([_t("Photograph your driver licence")],
                        [_t("Hi,\n\nOpen the link below on your phone to photograph your driver licence for your application.\n\nIf you didn't expect this email, you can ignore it.")], "Photograph licence"),
    "onboarding_document_request": ([_p("subject")], [_p("body")], None),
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
    master = next((b["email_address"] for b in boxes if b["is_master"]), None)
    by_id = {b["id"]: b for b in boxes}
    selectable = {c for c, _ in MODULES}
    out = []
    for b in boxes:
        d = dict(b)
        d["verified_at"] = d["verified_at"].isoformat() if d["verified_at"] else None
        d["last_ok_at"] = d["last_ok_at"].isoformat() if d["last_ok_at"] else None
        d["ready"] = d["lifecycle"] == "active" and d["active_config_id"] is not None
        d["departments"] = sorted(m for m, mid in routes.items() if mid == b["id"] and m in selectable)
        d["legacy_assignments"] = sorted(m for m, mid in routes.items() if mid == b["id"] and m not in selectable)
        out.append(d)
    effective = []
    for code, label in MODULES:
        mid = routes.get(code)
        box = by_id.get(mid) if mid else None
        effective.append({"module": code, "label": label, "mailbox": box["email_address"] if box else master, "override": box is not None,
                          "state": box["lifecycle"] if box else ("active" if master else None)})
    return {"mailboxes": out, "modules": [{"code": c, "label": l} for c, l in MODULES], "routes": routes, "effective": effective, "paused": paused}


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


async def department_conflicts(db: AsyncSession, tenant_id: int, mailbox_id: int, modules: list[str]) -> list[dict]:
    """Departments in ``modules`` already assigned to a DIFFERENT mailbox (the caller must confirm before replacing)."""
    rows = (await db.execute(text("""SELECT r.module, m.email_address FROM public.mailbox_module_routes r
        JOIN public.tenant_email_mailboxes m ON m.tenant_id=r.tenant_id AND m.id=r.mailbox_id
        WHERE r.tenant_id=:t AND r.module = ANY(CAST(:mods AS text[])) AND r.mailbox_id <> :m"""), {"t": tenant_id, "mods": modules, "m": mailbox_id})).all()
    return [{"module": r[0], "current": r[1]} for r in rows]


async def set_departments(db: AsyncSession, tenant_id: int, mailbox_id: int, modules: list[str], user_id: int) -> None:
    """Make this mailbox the outgoing mailbox of exactly ``modules``; departments it served before and no longer lists return to the main mailbox."""
    valid = {c for c, _ in MODULES}
    if not set(modules) <= valid:
        raise ValueError("unknown department")
    if not await db.scalar(text("SELECT 1 FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:i AND lifecycle IN ('active','suspended') AND NOT is_master"), {"t": tenant_id, "i": mailbox_id}):
        raise ValueError("Only a connected departmental mailbox can be assigned to departments.")
    await db.execute(text("DELETE FROM public.mailbox_module_routes WHERE tenant_id=:t AND mailbox_id=:m AND module = ANY(CAST(:all AS text[])) AND NOT (module = ANY(CAST(:mods AS text[])))"),
                     {"t": tenant_id, "m": mailbox_id, "mods": modules, "all": sorted(valid)})   # only selectable departments; a legacy assignment is kept
    for mod in modules:
        await db.execute(text("""INSERT INTO public.mailbox_module_routes (tenant_id, module, mailbox_id, created_by_user_id) VALUES (:t,:m,:i,:u)
            ON CONFLICT (tenant_id, module) DO UPDATE SET mailbox_id = EXCLUDED.mailbox_id"""), {"t": tenant_id, "m": mod, "i": mailbox_id, "u": user_id})
    await db.commit()
