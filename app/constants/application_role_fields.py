"""ONE source for how the ONE applicant application differs per application role (owner 2026-12-12).

The invite link's application type picks the config. The backend validates with it and sends the resolved config to the
applicant page and to the admin review page with the application (``role_config``), so there is no second copy in the
frontend. The DRIVER config is today's behaviour, unchanged. Adding a role = adding a dict here, not a new page. Every invitable application type has
an entry here (there is no second, simpler form).

Keys (all optional unless stated):
- ``driving``: the role uses the driving application checks (licence parser, driver documents, driver checks).
- ``labels``: text replacements (the page falls back to its own default text when a key is missing).
- ``hidden``: section / field / document keys that are not shown and therefore never required.
- ``extra_sections``: sections added for this role.
- ``documents``: step-4 slots in order: ``key, label, desc, required``. Every slot not listed is not shown.
- ``required``: ``tax_id`` (SIN/SSN needed to submit), ``licence_class`` (page check only, as today).
- ``licence_countries`` / ``address_countries``: allowed countries (empty = today's US and Canada).
- ``no_licence_option`` / ``photo_id_types``: the "I don't have a driver's licence" path.
- ``forced``: intake values this role always has (not asked).
- ``submit_required``: names of server checks run at submit (see ``missing_for_submit``).
"""

from __future__ import annotations

import copy
from typing import Any

_DRIVER_DOCUMENTS = [
    {"key": "dot_medical", "label": "DOT Medical Certificate", "desc": "Current DOT physical exam card", "required": True, "icon": "🏥"},
    {"key": "mvr", "label": "MVR (Motor Vehicle Record)", "desc": "From your state DMV, within 30 days", "required": True, "icon": "🚛"},
    {"key": "drug_test", "label": "Drug & Alcohol Test", "desc": "Pre-employment test results", "required": True, "icon": "🧪"},
    {"key": "psp_report", "label": "PSP Report", "desc": "Pre-Employment Screening from FMCSA", "required": True, "icon": "🔍"},
    {"key": "ss_card", "label": "Social Security Card", "desc": "For I-9 verification", "required": False, "icon": "🪪"},
    {"key": "employment_verification", "label": "Employment Verification", "desc": "W-2s or verification letters", "required": False, "icon": "📋"},
    {"key": "certificates", "label": "Certificates & Training", "desc": "HAZMAT, tanker, safety certs", "required": False, "icon": "🏆"},
    {"key": "void_cheque", "label": "Void Cheque / Direct Deposit", "desc": "For payroll setup", "required": False, "icon": "📜"},
]

PHOTO_ID_TYPES = [
    {"value": "ontario_photo_card", "label": "Ontario Photo Card"},
    {"value": "other_provincial_photo_card", "label": "Other provincial photo card"},
    {"value": "passport", "label": "Passport"},
    {"value": "permanent_resident_card", "label": "Permanent resident card"},
    {"value": "health_card_photo_qc", "label": "Health card with photo (Quebec)"},
]

_DRIVER_CONFIG: dict[str, Any] = {
    "driving": True,
    "labels": {},
    "hidden": [],
    "extra_sections": [],
    "documents": _DRIVER_DOCUMENTS,
    "required": {"tax_id": True, "licence_class": True},
    "licence_countries": [],
    "address_countries": [],
    "no_licence_option": False,
    "photo_id_types": [],
    "forced": {},
    "submit_required": [],
}

_DISPATCHER_CONFIG: dict[str, Any] = {
    "driving": False,
    "labels": {
        "page_title": "Dispatcher Application",
        "step1_title": "Driver's licence or photo ID",
        "step1_help": "Upload clear photos of both sides of your driver's licence, or tick the box below if you do not have one and use a photo ID.",
        "dl_details_heading": "Applicant details from ID",
        "tax_id_label": "SIN",
        "tax_id_placeholder": "XXX-XXX-XXX",
        "job_position_placeholder": "e.g. Dispatcher",
        "job_location_label": "City, province",
        "job_location_placeholder": "City, province",
        "docs_employment_verification_label": "Employment verification",
        "docs_employment_verification_desc": "T4s or verification letters",
        "docs_ss_card_label": "SIN card or letter",
        "docs_ss_card_desc": "Social Insurance Number card or confirmation letter",
    },
    "hidden": [
        "section.driving_experience",
        "section.company_information",
        "section.your_truck",
        "section.trailer",
        "section.pay_type",
        "job.equipment_operated",
        "job.subject_to_fmcsa",
    ],
    "extra_sections": [
        {
            "key": "dispatch_experience",
            "title": "Dispatch experience",
            "fields": [
                {
                    "key": "dispatch_years_experience",
                    "label": "Years of dispatch experience",
                    "type": "select",
                    "options": ["None", "Less than 1", "1-2", "3-5", "More than 5"],
                },
                {"key": "dispatch_systems_used", "label": "Systems used", "type": "text", "placeholder": "e.g. TMS, load boards"},
            ],
        }
    ],
    "documents": [
        {"key": "resume", "label": "Résumé", "desc": "Your current résumé", "required": False, "icon": "📄"},
        {"key": "ss_card", "label": "SIN card or letter", "desc": "Social Insurance Number card or confirmation letter", "required": False, "icon": "🪪"},
        {"key": "employment_verification", "label": "Employment verification", "desc": "T4s or verification letters", "required": False, "icon": "📋"},
        {"key": "void_cheque", "label": "Void Cheque / Direct Deposit", "desc": "For payroll setup", "required": False, "icon": "📜"},
    ],
    # Class, Restrictions, Conditions and Height are not required for this role.
    "required": {"tax_id": True, "licence_class": False},
    "licence_countries": ["CA"],
    "address_countries": ["CA"],
    "no_licence_option": True,
    "photo_id_types": PHOTO_ID_TYPES,
    # Always company payroll; the applicant is not asked.
    "forced": {"driver_pay_type": "payroll"},
    "submit_required": ["identity_or_licence"],
}

# The other roles (owner 2026-12-12): a copy of the Dispatcher config with a general "Experience" section instead of
# "Dispatch experience" and a position placeholder / page title per role. No role-specific extras yet.
_GENERAL_EXPERIENCE_SECTION: dict[str, Any] = {
    "key": "role_experience",
    "title": "Experience",
    "fields": [
        {
            "key": "role_years_experience",
            "label": "Years of experience in this role",
            "type": "select",
            "options": ["None", "Less than 1", "1-2", "3-5", "More than 5"],
        },
        {"key": "role_skills_used", "label": "Skills / tools used", "type": "text", "placeholder": "e.g. software, tools, certifications"},
    ],
}

# role -> (position placeholder, page title)
_GENERAL_ROLES: dict[str, tuple[str, str]] = {
    "HR": ("e.g. HR coordinator", "HR Application"),
    "MECHANIC": ("e.g. Mechanic", "Mechanic Application"),
    "PAYROLL": ("e.g. Payroll administrator", "Payroll Application"),
    "SAFETY": ("e.g. Safety coordinator", "Safety Application"),
    "OFFICE_ADMIN": ("e.g. Office administrator", "Office Admin Application"),
    "OTHER": ("e.g. your position", "Application"),
}


def _general_role_config(placeholder: str, page_title: str) -> dict[str, Any]:
    cfg = copy.deepcopy(_DISPATCHER_CONFIG)
    cfg["labels"]["job_position_placeholder"] = placeholder
    cfg["labels"]["page_title"] = page_title
    cfg["extra_sections"] = [copy.deepcopy(_GENERAL_EXPERIENCE_SECTION)]
    return cfg


APPLICATION_ROLE_FIELDS: dict[str, dict[str, Any]] = {
    "DRIVER": _DRIVER_CONFIG,
    "OWNER_OPERATOR": _DRIVER_CONFIG,  # reuses the driving application (owner 2026-12-07)
    "DISPATCHER": _DISPATCHER_CONFIG,
    **{role: _general_role_config(*texts) for role, texts in _GENERAL_ROLES.items()},
}

# Document slots that exist only on some roles' configs; they are accepted by the upload endpoint only when listed there.
PHOTO_ID_DOC_SLOTS = ("photo_id_front", "photo_id_back")


def _key(application_type: str | None) -> str:
    return (application_type or "DRIVER").strip().upper()


def is_application_type(application_type: str | None) -> bool:
    """True when the type has an application (an entry in APPLICATION_ROLE_FIELDS): the one list of invitable types."""
    return _key(application_type) in APPLICATION_ROLE_FIELDS


def role_config(application_type: str | None) -> dict[str, Any]:
    """Resolved config for an application type (a deep copy; callers may not mutate the source)."""
    return copy.deepcopy(APPLICATION_ROLE_FIELDS[_key(application_type)])


def is_driving_application(application_type: str | None) -> bool:
    """Driver-only things (licence parser, driver documents, driver checks, driver extension): DRIVER and OWNER_OPERATOR."""
    return bool(APPLICATION_ROLE_FIELDS.get(_key(application_type), {}).get("driving"))


def is_hidden(application_type: str | None, key: str) -> bool:
    return key in role_config(application_type)["hidden"]


def tax_id_required(application_type: str | None) -> bool:
    return bool(role_config(application_type)["required"].get("tax_id"))


def allowed_document_slots(application_type: str | None) -> frozenset[str]:
    cfg = role_config(application_type)
    slots = {d["key"] for d in cfg["documents"]}
    if cfg["no_licence_option"]:
        slots |= set(PHOTO_ID_DOC_SLOTS)
    return frozenset(slots)


def _text(v: Any) -> str:
    return str(v).strip() if v is not None else ""


def missing_for_submit(application_type: str | None, intake: dict[str, Any]) -> str | None:
    """First thing the role's config requires at submit that is still missing (None = fine)."""
    cfg = role_config(application_type)
    if "identity_or_licence" in cfg["submit_required"]:
        if intake.get("no_drivers_licence") in (True, "yes", "true", "1", 1):  # the page saves "yes" / "no"
            valid_types = {t["value"] for t in cfg["photo_id_types"]}
            if _text(intake.get("photo_id_type")) not in valid_types:
                return "Choose the type of photo ID."
            for key, label in (
                ("photo_id_issued_by", "Issued by"),
                ("photo_id_number", "ID number"),
                ("photo_id_expiry", "Expiry date"),
            ):
                if not _text(intake.get(key)):
                    return f"{label} is required for the photo ID."
            docs = intake.get("documents") if isinstance(intake.get("documents"), dict) else {}
            if not isinstance(docs.get("photo_id_front"), dict):
                return "Upload the front of your photo ID."
            if _text(intake.get("photo_id_type")) != "passport" and not isinstance(docs.get("photo_id_back"), dict):
                return "Upload the back of your photo ID."
        else:
            for key, label in (
                ("driver_license_number", "Licence number"),
                ("license_region", "Province issued"),
                ("license_expiry", "Expiry date"),
            ):
                if not _text(intake.get(key)):
                    return f"{label} is required for the driver's licence."
    countries = cfg["address_countries"]
    if countries and _text(intake.get("address_country")).upper() not in countries:
        return "The address country must be Canada."
    return None


def public_config(application_type: str | None) -> dict[str, Any]:
    """What the page receives: the resolved config for this application's type."""
    cfg = role_config(application_type)
    cfg["application_type"] = _key(application_type)
    return cfg
