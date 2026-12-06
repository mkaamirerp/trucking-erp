# Owner instruction 2026-12-07 — Regression evidence, credential country, idempotency, future dates, offer design (verbatim)

Before proceeding with the offer workflow, resolve the following outstanding issues.

### 1. Regression evidence
You modified approve_check, so provide a valid baseline comparison:
- test_approve_check.py — four reported failures.
- test_driver_read_model_people_canonical.py — one reported failure.
Compare the parent commit immediately before fff91e91 against fff91e91, using separate worktrees and equivalent test conditions.
Show exact failing test names and error messages at both commits. Fix any newly introduced regressions.
Do not disrupt the running Demo deployment to establish the baseline.

### 2. Credential issuing country
Approval correctly derives the issuing country, but People PATCH leaves it empty.
Investigate and correct the shared credential normalization path so that both workflows follow the same rules.
- Preserve explicitly provided valid countries.
- Derive the country only when the jurisdiction is unambiguous.
- Do not derive it from citizenship or residential address.
- Do not overwrite existing valid information during unrelated edits.
- Use the existing person_credentials table and service.
- Correct Person 137 through the authorized People workflow and verify the audit record.
No bulk correction of historical records.

### 3. Repeat approval and idempotency
You repeated hr-approve for application 174 and confirmed no duplicate credential.
Verify the entire transaction, not only the licence.
Compare before and after repeating final approval:
- Person records.
- Employee ID and sequence.
- Person roles.
- Payee records.
- Compensation profiles.
- Credentials.
- People documents.
- Hire packets.
- Employment and work details.
- Audit events.
- Application status and approval timestamps.
No duplicate records, unintended updates or duplicate business audit events should result from repeating an already completed approval.

### 4. Future dates
DriverCreate.v_no_future_dates currently rejects both future hire_date and future termination_date.
Investigate:
- Whether DriverCreate is still used by an active endpoint.
- Whether it is a legacy roster workflow.
- Which services own hire date, start date and termination date.
- Whether its validation conflicts with approved Onboarding and HR rules.
Do not introduce independent date rules in the legacy driver module.
Report the findings before changing this validation.

### 5. Original offer instruction
The original instruction already exists in main: `docs/owner_instructions/2026-12-05-hiring-stages-and-compensation-screen.md`
The previously deferred requirements are:
**Section 4 — Offer**
- Send offer generates the agreement PDF and sends one web page with three separate documents: the agreement to sign (required), the TD1 tax forms and the direct deposit form (both optional).
- Offer statuses: Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded.
- Withdraw and revise sends a new offer; the old one becomes Superseded.
- A declined offer does not reject the application.
- Terms are locked once the offer is sent.
**Section 5 — Checks per stage**
- Final approval is refused until the agreement is signed and compensation is complete.
- TD1 and bank never block final approval: no TD1 means the basic amount; no bank means a cheque.
**Section 6 — Final approval**
Final approval creates the Person, employment record, Employee ID and approved compensation, which is effective-dated. The signed PDF is kept with the application and on the Person.
Read the complete original instruction, including the temporary owner exception that deferred the offer functionality.
Also read the December 2 compensation decisions, Onboarding MASTER, People MASTER, Payroll MASTER §3F, approved compensation mockup and Golden Rules.
After resolving items 1–4, prepare the offer integration and database design for owner approval. Map all existing infrastructure and justify any proposed new storage.
Do not implement the offer workflow or create migrations yet.

### 6. Testing requirements
All functional and integration testing must be performed through the terminal against the actual running Demo containers, using real authenticated Demo accounts, existing APIs and database verification.
Automated regression tests supplement this testing.
No exhaustive browser testing. The owner performs visual acceptance.
Keep the existing instructions PARTIAL. Do not start New Assets or Dispatch D01.1.
