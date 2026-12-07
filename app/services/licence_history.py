"""Licence history for the People screen, built ONLY from relationships the system recorded (owner 2026-12-07, item 6).

Existing infrastructure, no new table:
- ``person_credentials`` rows (CDL and CDL_TEMPORARY, current and retired);
- ``people_documents`` / ``people_document_files`` (CDL_FRONT, CDL_BACK, CDL_TEMPORARY, current and retired);
- ``audit_events`` ``people_licence_renewed`` / ``people_temporary_licence_recorded``. From 2026-12-07 these events record the
  exact credential id, the document ids created, and the credential and documents they replaced.

A document is linked to a credential only by one of those records (or a temporary credential's own evidence_document_id).
For events written before the links were recorded, a credential is linked to its renewal event only when the credential's
created_at equals the event's created_at (both are the database transaction time, so they can only be equal inside one
transaction) and exactly one credential matches. Everything else is returned as unlinked historical evidence; nothing is
matched by guess (numbers, dates or order).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.people_document import PeopleDocument
from app.models.people_document_file import PeopleDocumentFile
from app.models.person_credential import CREDENTIAL_TYPE_CDL, CREDENTIAL_TYPE_CDL_TEMPORARY, PersonCredential
from app.models.tenant_audit_event import AuditEvent

DOC_TYPES = ("CDL_FRONT", "CDL_BACK", "CDL_TEMPORARY")


def _g(d: dict | None, *path: str) -> Any:
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


async def build_licence_history(db: AsyncSession, *, tenant_id: int, person_id: int) -> dict[str, Any]:
    creds = list((await db.scalars(select(PersonCredential).where(
        PersonCredential.tenant_id == tenant_id, PersonCredential.person_id == person_id,
        PersonCredential.credential_type.in_((CREDENTIAL_TYPE_CDL, CREDENTIAL_TYPE_CDL_TEMPORARY))
    ).order_by(PersonCredential.id))).all())
    docs = list((await db.scalars(select(PeopleDocument).where(
        PeopleDocument.tenant_id == tenant_id, PeopleDocument.person_id == person_id, PeopleDocument.doc_type.in_(DOC_TYPES)
    ).order_by(PeopleDocument.id))).all())
    files: dict[int, PeopleDocumentFile] = {}
    if docs:
        for f in (await db.scalars(select(PeopleDocumentFile).where(
                PeopleDocumentFile.tenant_id == tenant_id,
                PeopleDocumentFile.people_document_id.in_([d.id for d in docs])).order_by(PeopleDocumentFile.id))).all():
            files[int(f.people_document_id)] = f  # newest file of the document
    events = list((await db.scalars(select(AuditEvent).where(
        AuditEvent.tenant_id == tenant_id, AuditEvent.entity_type == "person", AuditEvent.entity_id == str(person_id),
        AuditEvent.action.in_(("people_licence_renewed", "people_temporary_licence_recorded"))
    ).order_by(AuditEvent.id))).all())

    cred_by_id = {int(c.id): c for c in creds}
    cred_event: dict[int, tuple[AuditEvent, str]] = {}      # credential id -> (event that created it, basis)
    replaced_by: dict[int, AuditEvent] = {}                  # credential id -> event that replaced it
    doc_cred: dict[int, tuple[int, str]] = {}                # document id -> (credential id, basis)

    for e in events:
        cf = e.changed_fields or {}
        if e.action == "people_licence_renewed":
            cid, basis = _g(cf, "licence_credential_id", "after"), "audit_recorded_link"
            if cid is None:
                same = [c for c in creds if c.credential_type == CREDENTIAL_TYPE_CDL and c.created_at == e.created_at]
                cid, basis = (int(same[0].id), "audit_same_transaction") if len(same) == 1 else (None, "")
            if cid is not None and int(cid) in cred_by_id:
                cred_event[int(cid)] = (e, basis)
                for key in ("cdl_front_image_replaced", "cdl_back_image_replaced"):
                    did = _g(cf, key, "after", "document_id")
                    if did is not None:
                        doc_cred[int(did)] = (int(cid), basis)
            old = _g(cf, "licence_replaced", "before")
            if isinstance(old, dict) and old.get("credential_id") is not None:
                replaced_by[int(old["credential_id"])] = e
                for ids in (old.get("document_ids") or {}).values():
                    for did in ids:
                        doc_cred.setdefault(int(did), (int(old["credential_id"]), "audit_recorded_link"))
        else:  # temporary licence
            cid = _g(cf, "licence_temporary_credential_id", "after")
            if cid is not None and int(cid) in cred_by_id:
                cred_event[int(cid)] = (e, "audit_recorded_link")
                did = _g(cf, "licence_temporary_documents", "after")
                if did is not None:
                    doc_cred[int(did)] = (int(cid), "audit_recorded_link")
    for c in creds:  # a temporary credential names its own current evidence document
        if c.credential_type == CREDENTIAL_TYPE_CDL_TEMPORARY and c.evidence_document_id is not None:
            doc_cred.setdefault(int(c.evidence_document_id), (int(c.id), "credential_evidence_document"))

    # The person's CURRENT licence images are, by definition, the images of the current licence (recorded fact: the
    # document is the current, active CDL_FRONT/CDL_BACK of this person).
    current_cdl = next((c for c in creds if c.credential_type == CREDENTIAL_TYPE_CDL and c.is_current), None)
    if current_cdl is not None:
        for d in docs:
            if d.doc_type in ("CDL_FRONT", "CDL_BACK") and d.is_current and d.is_active and int(d.id) not in doc_cred:
                doc_cred[int(d.id)] = (int(current_cdl.id), "current_licence_images")

    def doc_out(d: PeopleDocument) -> dict[str, Any]:
        f = files.get(int(d.id))
        return {"id": int(d.id), "doc_type": d.doc_type, "file_id": int(f.id) if f else None, "is_active": bool(d.is_active),
                "is_current": bool(d.is_current), "created_at": d.created_at, "retired_at": d.deactivated_at,
                "retired_reason": d.deactivated_reason, "link_basis": (doc_cred.get(int(d.id)) or (None, None))[1]}

    entries = []
    for c in creds:
        mine = [d for d in docs if doc_cred.get(int(d.id), (None,))[0] == int(c.id)]
        ev = cred_event.get(int(c.id))
        rep = replaced_by.get(int(c.id))
        entries.append({
            "credential_id": int(c.id), "credential_type": c.credential_type, "is_current": bool(c.is_current),
            "number": c.number, "region": c.region, "country": c.country, "class": c.class_,
            "issue_date": c.issue_date, "expiry_date": c.expiry_date,
            "front": next((doc_out(d) for d in reversed(mine) if d.doc_type == "CDL_FRONT"), None),
            "back": next((doc_out(d) for d in reversed(mine) if d.doc_type == "CDL_BACK"), None),
            "temporary_evidence": next((doc_out(d) for d in reversed(mine) if d.doc_type == "CDL_TEMPORARY"), None),
            "recorded_at": ev[0].created_at if ev else None, "recorded_basis": ev[1] if ev else None,
            "replaced_at": rep.created_at if rep else None, "replaced_by_audit_event_id": int(rep.id) if rep else None,
            # Evidence recorded earlier on 2026-12-07 (identity matching, then an ownership tick box; both since removed) is preserved as written.
            "identity_verification": _g(ev[0].changed_fields, "licence_identity_verification", "after") if ev else None,
            "ownership_confirmation": _g(ev[0].changed_fields, "licence_ownership_confirmation", "after") if ev else None,
            "verified_by_user_id": c.verified_by_user_id, "verified_at": c.verified_at,
        })
    linked = {int(d.id) for d in docs if int(d.id) in doc_cred}
    return {"entries": entries, "unlinked_documents": [doc_out(d) for d in docs if int(d.id) not in linked]}
