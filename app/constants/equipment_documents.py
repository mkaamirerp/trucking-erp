"""Controlled equipment document types (owner 2026-12-07).

Fleet keeps its own documents in ``fleet_documents.doc_type``; applicants attach the same kinds of file to their
application (``intake_payload.documents``) until staff register the truck or trailer in Assets. Bill of sale is a
Fleet/staff document only: the application does not ask for it (Onboarding MASTER §7A).
"""

from __future__ import annotations

EQUIPMENT_DOCUMENT_TYPES: tuple[str, ...] = (
    "registration",
    "annual_safety_inspection",
    "emissions_certificate",
    "bill_of_sale",
)

# Application document slots (Owner-Operator track): "<unit>_<equipment document type>".
APPLICANT_EQUIPMENT_DOC_SLOTS: dict[str, tuple[str, str]] = {
    "truck_registration": ("truck", "registration"),
    "truck_annual_safety_inspection": ("truck", "annual_safety_inspection"),
    "truck_emissions_certificate": ("truck", "emissions_certificate"),
    "trailer_registration": ("trailer", "registration"),
    "trailer_annual_safety_inspection": ("trailer", "annual_safety_inspection"),
}
