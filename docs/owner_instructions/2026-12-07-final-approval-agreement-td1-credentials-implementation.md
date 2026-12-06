# FINAL OWNER APPROVAL — Agreement architecture, TD1, credentials and implementation (verbatim, 2026-12-07)

Reference: commit `dc0a7633`.

The owner has reviewed your report and approved the remaining architectural decisions. Follow the instructions below in the specified implementation order.

## 1. Final database architecture — APPROVED
### New tenant tables
1. `compensation_agreements`
2. `agreement_signatures`
3. `payee_bank_accounts`
4. `person_tax_claims`
### New platform table
5. `platform_tax_form_templates`
### Existing tables
- Extend `application_access_tokens`.
- Reuse `people_documents`.
- Reuse `people_document_files`.
- Reuse `person_credentials`, including the implemented temporary CDL extension.
- Reuse `compensation_profiles`.
- Reuse `audit_events`.
- Reuse the implemented `platform_tenants.offer_validity_days` setting.
No separate `agreement_access_tokens` table.
No duplicate compensation, credential, banking, tax or audit infrastructure.

## 2. Shared token infrastructure — APPROVED
Approve Onboarding MASTER §7A.1 with the following final rules:
- Keep the existing `application_access_tokens` table name.
- Make `application_id` nullable.
- Add `agreement_id`.
- Enforce purpose-specific constraints.
- Enforce tenant-scoped foreign keys.
- Bind agreement tokens to the exact agreement version.
- Preserve existing application token functionality.
- Reuse existing hashing, expiry, revocation and rate-limiting services.
- Do not create fake applications for existing employees.
### Token expiration
An accepted agreement does not automatically expire.
However, access tokens always have finite validity.
- Use the existing company-configured validity period, default 14 days.
- Signing does not immediately revoke the access token.
- Signing prevents another signature from being created.
- The applicant can complete TD1 and direct-deposit information while the token remains valid.
- If the token expires, authorized HR staff can issue a fresh link without requiring another agreement signature.
- Resending unchanged terms does not create another agreement version.
- Withdrawal, supersession and completed final approval revoke the applicable tokens.
- Post-hire agreement access must also have a defined completion and revocation lifecycle.
Agreement validity and access-token validity are separate concepts.

## 3. TD1 architecture — APPROVED
Approve both proposed tables:
- Tenant: `person_tax_claims`.
- Platform: `platform_tax_form_templates`.
### Platform responsibility
TruckERP's platform administrator maintains the official blank government forms centrally.
Maintain forms by:
- Country and applicable jurisdiction.
- Tax year.
- Form code.
- Official revision.
- Effective date.
- PDF storage reference.
- PDF hash.
- Applicable field mapping.
Support revised government forms within the same tax year without overwriting historical templates.
Do not require every company to upload its own blank TD1 forms.
Obtain official Canadian forms from the appropriate government sources.
### Employee tax claims
Store structured amounts for:
- Federal total claim amount.
- Provincial or territorial total claim amount.
Each declaration must retain:
- Applicable jurisdiction.
- Tax year.
- Total claim amount.
- Effective date.
- Signed source document reference.
- Source document hash.
- Official template version and hash.
- Submission and verification evidence.
- Historical versions.
Before hiring, link the declaration to the application.
At final approval, link the same record to the Person. Do not copy the authoritative claim record into another table.
Tax declarations remain independent of compensation agreements.
Changing or withdrawing a compensation agreement must not invalidate a tax declaration.
### Effective dates
Future tax declarations must not prematurely supersede the currently applicable declaration.
Payroll must eventually select the applicable verified declaration for the relevant tax year and payment date.
No Payroll tax calculations are authorized in this implementation.

## 4. Fillable and scanned TD1 forms — APPROVED
Support both formats.
### Fillable official PDF
- Prepopulate applicable existing employee information.
- Employee completes and signs the form.
- Extract the total claim amount from the applicable PDF field.
- Show the extracted amount for employee confirmation.
### Scanned or handwritten PDF
- Accept the completed signed official form.
- Use AI extraction where appropriate.
- Require the employee to verify the extracted amount.
- If extraction fails, allow the employee to enter and confirm the amount from their completed form.
### Important rules
HR may review the submitted document and request corrections.
HR must not independently enter, alter or invent the employee's tax declaration.
A submitted but unreadable form must be distinguishable from a form that was never submitted.
Flag unresolved extraction or verification problems. Do not silently substitute a default declaration.
Retain the original signed form as evidence.
TD1 submission remains optional for final hiring approval.

## 5. Agreement templates — APPROVED
Maintain four centrally managed agreement templates:
1. Employment agreement — non-driving employees.
2. Company Driver agreement — employees on payroll.
3. Driver Inc. service agreement.
4. Owner-Operator agreement.
All four use the same agreement engine and PDF-generation service.
Automatically populate applicable approved information:
- Company legal information.
- Employee or contractor information.
- Applicable corporation information.
- Compensation method and rates.
- Payment frequency and conditions.
- Applicable deductions.
- Applicable fuel arrangements.
- Escrow arrangements.
- Effective dates.
- Other approved employment or service terms.
Use ReportLab.
Retain template versioning, template hashes and immutable signed agreements.
Prepare actual contractual wording for owner review.
The template architecture is approved. The actual legal wording is not yet approved.
Do not invent contractual obligations or deductions.
Appropriate legal review is required before production use.

## 6. Licence corrections — FIRST IMPLEMENTATION PRIORITY
The implementation in `dc0a7633` has outstanding issues that must be corrected before we continue.
### 6.1 Shared licence validation
The permanent licence authorization function currently checks expiry without sufficiently checking the rest of the credential.
Use one shared validation service for Onboarding, People corrections, renewal and operational driving authorization.
Validate applicable:
- Licence number.
- Issuing jurisdiction.
- Canonical issuing country.
- Issue date.
- Expiry date.
- Issue date not in the future.
- Issue date not after expiry.
- Applicable licence class.
- Restrictions and conditions.
- Required verification evidence.
Do not treat an incomplete credential as valid simply because its expiry date is in the future.
Distinguish general credential validity from authorization for a particular driving assignment.
Do not invent jurisdiction-specific driving rules. Identify any missing policy or operational information required for accurate class and restriction enforcement.
### 6.2 Country normalization
Use consistent canonical country codes.
Recognized equivalents such as CA, CAN and Canada must not undermine duplicate credential protection.
Investigate existing stored values and normalization implications before changing historical records.
Use the same country and region validation across all credential workflows.
### 6.3 Licence correction
Corrections update the existing current credential.
A corrected number, region, country or date must not create a false renewal.
Preserve audit evidence.
### 6.4 Renewal and image replacement
The existing renewal endpoint allows renewal without staged images.
This permits new licence information to remain associated with old licence images.
Correct this.
Renewal must represent an actual new licence.
- Upload applicable new images.
- Reuse the existing parser.
- Hydrate extracted values.
- Allow authorized verification and correction.
- Save the verified credential and corresponding documents together.
- Retire superseded licence documents and files.
- Preserve required historical evidence.
If only one side is applicable or available, do not leave the old opposite-side image displayed as part of the new licence.
Define the appropriate missing-image workflow.
Do not require fabricated document images.
### 6.5 Staging security
Review the staged image implementation.
A valid path prefix alone is not sufficient protection.
Ensure staged files belong to the correct tenant, Person and renewal operation.
Prevent:
- Replaying completed renewal requests.
- Reusing consumed staged images.
- Mixing images from unrelated renewal sessions.
- Using front images as back images or vice versa.
- Access to another Person's staged documents.
- Uncontrolled accumulation of unused staged files.
Validate actual file content, not only the declared MIME type.
Use controlled staging expiration and cleanup without deleting referenced historical business documents.
### 6.6 Renewal idempotency and atomicity
Repeated submission of the same renewal must not create multiple credential versions or duplicate document records.
Record meaningful audit evidence even when a replacement licence has identical visible field values.
Ensure credential renewal, document promotion and business audit events are consistent.
If the transaction fails, the previous credential and documents remain authoritative.
Handle unreferenced storage files safely.
### 6.7 Temporary licence verification
The temporary licence service must verify more than the existence of a document row.
Confirm the evidence belongs to the correct tenant and Person and contains the applicable uploaded file.
Verify:
- Document type.
- Evidence availability.
- Applicable document status.
- Issuing jurisdiction.
- Validity period.
- Restrictions.
- Verification actor and timestamp.
Retain the exact verified evidence version.
Do not allow an empty, missing or inappropriate document record to establish driving authorization.
Retire temporary authorization only when the replacement permanent licence satisfies the applicable authorization requirements.
Do not retire it solely because the new expiry date is in the future.
### 6.8 Dispatch enforcement
The shared credential service must be the authoritative source of driving authorization.
Investigate every applicable Dispatch assignment and operational execution path.
Identify which paths consume the shared authorization function and which bypass it.
Prevent invalid driving work without introducing a separate Dispatch credential model.
Consider licence expiration between assignment and trip execution.
Do not automatically cancel, delete or unassign existing trips carrying freight.
Follow the existing freight custody rules.
Do not start the deferred Dispatch D01.1 redesign.

## 7. People-side licence screen — SECOND IMPLEMENTATION PRIORITY
Complete the actual People UI.
The backend alone is not completion.
Provide an authorized staff workflow to:
- View current licence information and images.
- Correct existing licence information.
- Upload a replacement licence.
- Run the shared DL parser.
- Review extracted fields.
- Correct extracted fields.
- Confirm and save renewal.
- Record temporary driving authorization.
- View the derived driving authorization status.
Use the existing People profile and document components.
Do not create another People directory or another licence management module.
The People screen must be visually accepted by the owner.

## 8. Agreement schema and constraints — THIRD IMPLEMENTATION PRIORITY
The final five-table architecture is approved.
Before applying migrations, finalize and verify the exact schema against these requirements.
### Agreements
- Initial hiring agreements link to an application.
- Post-hire agreements link to an existing Person.
- No fake applications.
- No Person or Employee ID before final hiring approval.
- At final approval, link the same agreement record to the Person.
- Validate that the application and Person represent the same hiring relationship.
- Use tenant-scoped foreign keys.
- Enforce agreement number and version uniqueness.
- Prevent concurrent active agreement conflicts.
- Preserve immutable frozen terms.
- Preserve signed PDFs and signature evidence.
- Keep Accepted and Applied separate.
### Compensation
Initial hiring acceptance must not create an approved compensation profile before final hiring approval.
At final approval, apply exactly the signed terms using existing authorized services.
Future compensation changes must use the same agreement engine and existing effective-dated compensation infrastructure.
Respect closed pay periods and previously processed settlements.
Do not rewrite historical compensation or Payroll results.
Resolve the start-date validation issue where the proposed start date passes while signature or final approval is pending.
Do not silently change a signed effective date.
### Signatures
Support both typed and drawn signatures.
Store applicable signer identity, consent wording/version, timestamp, document hashes and signature evidence.
Explicitly enforce tenant relationships in the signature table.
Prevent repeated signing from creating duplicate signature records.
Never modify signed evidence.
### Banking
Approve `payee_bank_accounts` as the permanent authoritative banking location.
Before hire, associate the record with the application.
At final approval, link the same record to the appropriate Payee.
Banking changes remain independent of compensation agreements.
Future banking changes must not prematurely replace the currently applicable payment destination.
Retain historical versions.
Direct deposit remains optional.
No bank information means payment by cheque.

## 9. Encryption and sensitive information
Before implementing banking storage, verify the actual PII encryption configuration inside Demo.
The current helper uses one Fernet key.
A `key_version` column alone does not implement key versioning or rotation.
Provide:
- Successful encryption and decryption using non-sensitive test data.
- A secure key versioning and rotation design.
- Secure backup and recovery arrangements.
- Failure-closed behavior when encryption is unavailable.
- Appropriate permissions for sensitive information.
- Audited access to sensitive information without logging its values.
Never expose actual encryption keys in the report.
Never expose full banking details, SIN values or other sensitive information in ordinary API responses, logs or unrestricted documents.

## 10. Offer and applicant screens — FOURTH IMPLEMENTATION PRIORITY
Preserve the approved seven-stage hiring workflow:
1. Application received.
2. Screening completed.
3. Application approved.
4. Offer prepared.
5. Offer sent.
6. Offer accepted.
7. Final approval — Hired.
Combined and Segmented use the same backend services and authorization infrastructure.
At Send Offer:
- Freeze the approved terms.
- Generate the agreement PDF.
- Store the template and document evidence.
- Issue the secure version-specific access link.
- Send the applicant email.
- Record the actual expiry using the company setting.
The applicant page provides three independent items:
1. Agreement — mandatory signature.
2. TD1 — optional.
3. Direct deposit — optional.
Preserve offer lifecycle rules, including:
- Draft.
- Sent.
- Accepted.
- Declined.
- Withdrawn.
- Expired.
- Superseded.
Declining an offer does not automatically reject the application.
Revising terms creates a new version requiring another signature.
Resending unchanged terms does not create a new version.
Signed agreements do not automatically expire.
Use the existing Casbin permission infrastructure, without hardcoded occupational HR roles.

## 11. Testing and owner acceptance — FIFTH PRIORITY
All functional acceptance testing must use actual running Demo containers.
Use:
- Real authenticated users.
- Existing business APIs.
- Actual database verification.
- Actual stored documents and hashes.
- Actual permission enforcement.
Pytest supplements functional testing.
Do not use direct database inserts to bypass normal business workflows for acceptance tests.
Test:
- Licence corrections.
- Licence replacement.
- Temporary authorization.
- Invalid or incomplete credentials.
- Duplicate renewal submission.
- Document replacement failure and rollback.
- Agreement creation and delivery.
- Typed and drawn signatures.
- Double-sign protection.
- Withdrawal and revision.
- Token expiry and resend.
- Post-signature completion of TD1 and banking.
- Fillable and scanned TD1 documents.
- Effective-dated tax and banking changes.
- Initial hiring final approval.
- Post-hire compensation agreements.
- Approval idempotency.
- Tenant isolation.
- Lower-privilege authorization.
Cross-tenant and lower-privilege testing remain BLOCKED until suitable real test accounts and tenants are available.
Do not report those checks as PASS without evidence.
The owner performs visual acceptance.

## 12. Mandatory signature enforcement — SIXTH PRIORITY
The temporary unsigned-hiring exception remains until the complete agreement workflow has passed Demo testing and owner acceptance.
Its removal is already recorded in root TODO.md.
After acceptance:
- Remove the temporary bypass.
- Require a valid signed agreement before final hiring approval.
- Enforce the rule in Combined and Segmented modes.
- Apply it to unfinished applications.
- Preserve historical approved hires.
- No fabricated signatures.
- No backdated agreements.
- No permanent administrator override.
- No company setting to disable mandatory signatures.
Do not remove the temporary exception prematurely.

## 13. Fleet audit — SEVENTH PRIORITY
After the preceding work, complete the separately approved Fleet audit task.
Use existing `audit_events` and `write_audit_event`.
Audit critical truck and trailer changes, ownership changes, document changes, unit number changes, archiving and reactivation.
Business changes and their critical audit records must be atomic.
Do not introduce another audit system.

## 14. Historical Demo records
The five previously corrected CDL records are accepted based on the reported evidence.
Leave persons 130 and 131 flagged until valid licence information is available.
Do not fabricate licence numbers.
Preserve historical credentials 4 and 17 for Person 137.
No unauthorized deletion or collapsing of historical records.
Identify generated test documents and test data accurately in the report.
Do not represent generated Demo fixtures as genuine verified driving licences.

## 15. Deployment hygiene
The earlier deployment reported only 2.9 GB free disk space, below our established 3 GB minimum.
Confirm current disk capacity before another build or deployment.
Resolve the shortage before proceeding if necessary.
Do not delete database volumes, application documents or historical business evidence.
Report actual before-and-after disk availability.

## 16. Documentation
Save this complete instruction verbatim in the owner instructions folder.
Update the INDEX.
Reconcile:
- Onboarding MASTER.
- People MASTER.
- Payroll MASTER.
- Relevant DL parser documentation.
- Relevant Dispatch documentation.
- Fleet documentation.
- Root TODO.md.
Consolidate superseded proposals into the canonical sections.
Do not leave contradictory architecture instructions in §7 and §7A.
Clearly distinguish approved, proposed, built, tested and owner-accepted functionality.
Do not create competing standalone architecture documents.
Follow all six Golden Rules.

## 17. Approved implementation sequence
The owner approves this order:
1. Correct outstanding licence validation and renewal issues.
2. Complete the People-side licence screen.
3. Implement approved agreement, signature, banking and TD1 tables and shared token extension.
4. Build offer, signature and optional document submission screens, including the shared engine for future compensation agreements.
5. Complete end-to-end Demo testing and owner acceptance.
6. Remove the temporary unsigned-hiring bypass.
7. Complete the separate Fleet audit task.
Proceed in controlled slices in this order.
The final architectural direction is approved. Do not reopen already approved decisions.
If a genuinely new schema requirement or architectural conflict is discovered, report it before introducing an unapproved design.
New Assets and Dispatch D01.1 remain deferred.

## 18. Report back
For each numbered item, provide:
- DONE, PARTIAL, NOT DONE or BLOCKED.
- Actual changes.
- Existing infrastructure reused.
- Commit hashes.
- Migration revisions, where applicable.
- Actual terminal test evidence.
- Regression results.
- Known limitations.
- Remaining blockers.
Do not mark backend-only work as a completed UI workflow.
Do not claim owner acceptance before the owner performs it.
**Confirm that you received all 18 sections before proceeding.**

END OF INSTRUCTION.
