# People licence workflow — Owner acceptance feedback and final corrections

Reference commits: `00c51c4b`, `0a7c4e51`, `d38863b7`.

The owner tested the People licence replacement screen and successfully replaced a driving licence.

The replacement correctly left the Person's name and unrelated information unchanged.

The original application history also remained unchanged. This is correct and must be preserved.

Complete the following corrections before closing slice 2.

## 1. Mandatory licence identity verification

The owner raised the following scenario:

> Stored name is Ranjeet Singh and I uploaded a DL of Tim Jackson.

Currently, the renewal workflow does not adequately verify that the uploaded licence belongs to the selected Person.

The existing DL parser already extracts first name, last name and date of birth. However, the People renewal service excludes these fields from its returned renewal data.

Reuse the existing parser to extract identity information for verification.

### Identity comparison

Compare the following against the existing Person:

- First name.
- Last name.
- Date of birth.

Display the stored and extracted information side by side, with a clear match or mismatch indicator.

### Business rules

- Matching identity: allow renewal.
- Capitalization and insignificant formatting differences: allow.
- Minor spelling or middle-name differences: flag for authorized manual verification.
- Clearly different identity: block renewal.
- Date of birth mismatch: block renewal pending resolution.
- Missing identity information or unreadable barcode: require authorized manual identity verification against the uploaded document.
- Legal name change: resolve separately through the existing People identity correction workflow.

Do not provide an unrestricted override for a clearly different identity.

### Backend enforcement

Identity verification must not be a frontend-only check.

Bind the original extracted identity information to the secure renewal staging session.

Do not trust editable frontend values as proof that the uploaded identity matches the Person.

Recheck the identity against the authoritative Person record when saving.

Record the verification outcome, actor, timestamp and any authorized manual verification reason in the existing audit infrastructure.

Apply the same identity verification principle to temporary driving licences.

### Important

The extracted name and date of birth are used for verification only.

Licence replacement must never automatically change:

- Person name.
- Date of birth.
- Address.
- Employee ID.
- Employment.
- Compensation.
- Payee.
- Roles or permissions.
- Equipment assignments.
- Unrelated documents.

## 2. Original application history — accepted

The owner confirmed that the original application history remains locked and its driving licence is not replaced.

This is the correct behaviour.

- Original application information remains unchanged.
- Original application licence images remain unchanged.
- Original submission and approval snapshots remain immutable.
- People holds the current driving licence information.
- Previous People credentials and images remain historical evidence.
- Dispatch and future Safety consume current authoritative People credentials.

Do not change this behaviour.

Follow GR-1 and GR-5.

## 3. Temporary licence verification API response

The following fields were added to `PersonCredentialOut`:

- `verified_by_user_id`
- `verified_at`
- `evidence_document_id`

However, `credential_to_out()` does not populate them.

Correct the serialization so the People screen receives the actual verification information.

The screen must distinguish between:

- Verified temporary licence.
- Unverified temporary licence.
- Expired temporary licence.
- Verification invalidated by evidence replacement or removal.

Do not display an old verification timestamp as proof that the current evidence is still verified.

## 4. Temporary licence submission must be atomic

The current frontend performs three separate operations:

1. Create the temporary licence document.
2. Upload the document file.
3. Record and verify the temporary credential.

If the third operation fails, the document and file already exist.

Retrying can create duplicate documents.

Reuse the existing secure staging and document infrastructure to make temporary licence verification a controlled operation.

Validate the identity, licence information and evidence before promoting them into authoritative records.

The credential, document promotion and required audit event must succeed together.

Failed or repeated submissions must not create duplicate authoritative documents or credentials.

Preserve the previous valid authorization if the replacement operation fails.

## 5. Authorization badge wording

The current screen displays "Authorized to drive."

This overstates what the system currently verifies because the following Safety policies remain outstanding:

- Licence class versus assigned equipment.
- Licence restrictions and conditions.
- Jurisdiction-specific operational requirements.

Use clearer wording:

- Driving licence valid.
- Temporary driving licence valid.
- Driving licence expired.
- Driving licence missing.
- Driving licence incomplete.
- Temporary licence verification required.

Clearly distinguish general credential validity from authorization for a specific driving assignment.

Do not implement new Safety policies in this slice.

## 6. Historical licence and document relationships

Currently, historical licence records and historical images are displayed as separate collections.

Each historical licence should display its corresponding images and relevant information together.

Include, where available:

- Licence number.
- Issuing jurisdiction.
- Class.
- Issue date.
- Expiry date.
- Front image.
- Back image.
- Replacement date.
- Relevant verification and audit information.

Investigate existing credential, document and renewal audit relationships before proposing any schema change.

Do not associate historical images with a licence based on guesswork.

If an older relationship cannot be established reliably, identify it as unlinked historical evidence.

Do not create another history table without approval.

## 7. Required functional testing

Use actual Demo containers and the real People screen.

Test:

- Correct Person's licence replacement.
- Completely different Person's licence upload.
- Matching name but different date of birth.
- Capitalization differences.
- Minor name differences.
- Unreadable barcode and manual verification.
- Temporary licence identity verification.
- Temporary licence submission with invalid dates.
- Repeated temporary licence submission.
- Evidence replacement invalidating verification.
- Historical licence and image relationships.
- Unchanged Person identity after successful renewal.
- Unchanged original application snapshot and images.
- Unchanged current credential and documents after a rejected identity mismatch.

Use clearly identified synthetic Demo test fixtures where necessary.

No direct database writes to bypass the normal workflow.

Verify actual database records and audit events.

Pytest is supplementary.

## 8. Scope and acceptance

The owner successfully tested the existing replacement functionality.

The People licence workflow remains PARTIAL until these corrections are completed and visually accepted.

Do not start slice 3 or agreement migrations yet.

Fleet audit, New Assets and Dispatch D01.1 remain deferred.

Save this owner instruction verbatim, update the INDEX and reconcile the relevant MASTER documents.

Maintain all six Golden Rules.

Report each numbered item with actual terminal and browser evidence, changed files, commit hashes and remaining blockers.

END OF INSTRUCTION.
