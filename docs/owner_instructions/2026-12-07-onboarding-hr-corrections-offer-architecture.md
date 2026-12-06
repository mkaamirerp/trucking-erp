# Owner instruction 2026-12-07 — Onboarding and HR corrections and offer architecture (verbatim)

Save the owner's instruction verbatim and update the owner instructions INDEX. Read the relevant MASTER documents and all six Golden Rules before making changes.

## 1. Driving licence — owner decision

Owner's exact words:

> Ok AI reads the data for DL and hyderate if anytihg is wrong or missing we fix it so the same goes for future we can fix things no new record just a change and save everywhere it belongs if DL is expired we upload a new DL so Only DL Information change noting else old DL is discarted and new DL takes place

### Corrections
When AI extracts driving licence information, it hydrates the existing fields. The applicant or authorized staff can correct incorrect or missing information.
After hiring, authorized staff can also correct the existing licence through People.
A correction must:
- Update the existing credential, not create another credential.
- Record the change through the existing audit service.
- Reflect the corrected information everywhere through the authoritative credential record.
- Preserve the original submitted application evidence.
- Never create a false licence renewal.
Person 137's credential 17 was created merely because an issuing country was missing from credential 4. That is a correction, not a renewal.
Investigate the existing credential versioning service and correct this behaviour. Do not independently delete existing historical records.

### Licence renewal or replacement
When a new driving licence is uploaded:
- Reuse the existing DL parser.
- Hydrate the licence information.
- Allow the user to verify and correct extracted values.
- Replace the current licence information and images.
- Remove the old licence from operational use and current display.
- Preserve necessary historical evidence and audit history in accordance with GR-5.
Nothing else about the Person changes: employment, compensation, Employee ID, Payee, occupational roles, permissions and equipment assignments remain unchanged.

### Issuing country
Reuse the shared country_from_licence_region function.
Recognized jurisdiction codes should populate missing issuing countries. Conflicting country and jurisdiction values must be identified and corrected rather than silently accepted or overwritten.
Onboarding and People must follow the same credential rules.
No new licence tables or duplicate authoritative fields.

## 2. Regression tests
The five reported failures have been demonstrated to exist before the recent changes.
However, the four approve-check tests are outdated because they precede the stage-3 approval requirement.
Update their fixtures and expectations to reflect the approved hiring stages while preserving the original business assertions.
Investigate the remaining DriverOut phone validation failure against the current People-based architecture.
Do not remove meaningful tests or weaken business validation simply to obtain passing results.

## 3. Legacy DriverCreate
Confirm all references, imports, endpoints and consumers.
Driver is a role, not a separate person entity.
Remove genuinely unused DriverCreate functionality through a controlled cleanup. Do not remove shared roster read functionality or anything still consumed by Dispatch.
No database changes.

## 4. Documentation organization
The proposed OFFER_WORKFLOW_DESIGN.md must not become another independent specification.
Move its relevant content into the Onboarding MASTER under a clearly marked proposed offer architecture section.
Reconcile references with People MASTER, Payroll MASTER and the existing owner instructions.
Verify that nothing is lost before removing the redundant design file.
Owner instructions remain separate verbatim decision records.

## 5. Offer architecture — revise proposal before implementation
The existing seven-stage hiring workflow remains unchanged.
A dedicated offer/agreement record is justified in principle because offers have independent versions, statuses, signatures and immutable evidence.
However, the current hiring_offers proposal is not approved for implementation.
Revise the design to address:

### One agreement infrastructure
Support both:
- Initial hiring agreements linked to an application.
- Future compensation agreements for an existing Person.
Do not design a second signing engine for post-hire compensation changes.
Reuse existing compensation profiles and effective-dated employment terms.

### Independent tax and banking information
TD1 and direct deposit information must not depend on an individual compensation offer version.
Changing compensation does not change banking information.
Withdrawing or revising an offer must not require the applicant to re-enter unchanged banking or tax information.
Identify the permanent authoritative location for these facts now. Do not introduce temporary storage that will later create duplication.
Map existing People, Payee, document and encryption infrastructure before proposing new storage.

### Offer lifecycle and security
Resolve:
- Revision or withdrawal after acceptance but before final approval.
- Expiry of unsigned offers versus already accepted agreements.
- Resending an existing offer versus creating a new version.
- Tokens scoped to the exact offer version.
- Agreement template versioning.
- Concurrent signing and withdrawal.
- Email delivery failures and retries.
- Signature evidence and immutable PDF integrity.
- Verification that final approval applies precisely what the applicant signed.
- Protection of bank details, tax information and sensitive documents.

### Permissions
Use the existing capability-based RBAC and Casbin infrastructure.
Do not hardcode occupational HR roles.
Combined and Segmented modes use the same services, with authorization determining who performs each action.

## 6. Decisions not yet finalized
Keep the following visible for owner discussion:
- Historical missing-CDL backfill.
- Expired licence hiring and operational eligibility rules.
- Fleet audit scope.
- Final agreement schema.
- PDF generation dependency.
- Electronic signature method and agreement wording.
- Offer expiry.
- Official TD1 forms versus structured forms.
- Permanent banking and tax information storage.
- Activation of mandatory signature enforcement.
Do not treat recommendations as approved owner decisions.

## 7. Testing
All functional and integration testing must run through the terminal against actual running Demo containers, using real authenticated Demo accounts, normal APIs and database verification.
Pytest supplements functional testing.
Verify licence correction without creating another credential, actual licence renewal, audit history, document replacement, correct roster information and no unintended changes to other Person records.
The owner performs visual acceptance.

## 8. Scope and reporting
Complete the authorized licence corrections and controlled cleanup. Prepare the revised offer architecture for approval.
No offer workflow implementation or schema migration yet.
Do not start New Assets or Dispatch D01.1.
Commit and push authorized changes to main. Report PASS, FAIL, BLOCKED and outstanding owner decisions with actual evidence and commit hashes.
Follow all six Golden Rules.
