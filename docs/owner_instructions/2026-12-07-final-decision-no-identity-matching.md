# 2026-12-07 — Final owner decision: People driving licence verification (saved verbatim)

The owner has decided to discontinue automatic identity matching in the People licence upload and replacement workflow.

The administrator is responsible for ensuring that the uploaded driving licence belongs to the correct Person.

1. Remove the automatic identity comparison, mismatch blocking, similarity checks and manual verification reason requirements introduced for People licence replacement and temporary licence uploads.
2. Discontinue the OCR investigation entirely.
3. Remove unused OCR benchmark environments and models.
4. Retain the existing PDF417 parser for extracting and hydrating licence fields.
5. Allow the administrator to review, correct and save the extracted information.
6. Display a simple confirmation: "I confirm that this driving licence belongs to the selected person."
7. Record the administrator and timestamp using the existing audit infrastructure.

Preserve all previously approved functionality:

- Licence correction updates the current record.
- Licence replacement creates a new credential version.
- Previous credentials and images remain in history.
- Person identity and unrelated information remain unchanged.
- Original application history remains locked.
- Temporary licence functionality remains intact.
- Licence validity, expiry, document evidence and Dispatch eligibility checks remain intact.
- Existing permissions, tenant isolation, staging security, atomicity and audit requirements remain intact.

Do not modify the Onboarding parser, Rate Confirmation parser or other OCR implementations.

Preserve previous audit evidence. Remove only the unnecessary identity verification code and associated UI requirements introduced in this slice.

Record this as the final owner decision, supersede the previous identity-matching and OCR instructions, and update the MASTER documents and INDEX.

Complete regression testing and present the final People licence screen for acceptance.

Do not spend further time investigating OCR
