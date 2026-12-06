# Onboarding — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance (updated 2026-12-02):** People, Onboarding and HR are one domain (`docs/people/MASTER.md` §1A). People & HR are ONE functional owner of hiring approval, current and historical Employment, compensation agreements, pay schedule/holds and employment lifecycle. In both modes only the **final approval** (hiring stage 7, §1.0) is the hire: it assigns the Employee ID and creates the active Person. Screening, recommending and approving the application are not the hire. Preserve reviewed terms and snapshot, ensure ordering cannot overwrite approver settings (AGY P1-01), prevent approved application compensation edits (P1-04), and verify duplicate identities, audit and document rollback (P1-07/09). Unified Employment table remains proposed/not built.



**Status:** owner rules locked 2026-11-16; **hard rule §1.0 added 2026-11-20 (overrides every other line in this file and in other docs)**. Merged from `Onboarding_Rules.md` and `people_driver/UNIVERSAL_PEOPLE_HIRING_ARCHITECTURE_2026-11-09.md` (both deleted; in git history) and People MASTER §3 (moved here). "Code today" lines checked against `people-slice-1`.

**Scope:** the application workflow, hiring approvals, applicant documents, the application lifecycle and the hand-off into People.
**Not here:** licence capture and decoding → [`../dl_parser/MASTER.md`](../dl_parser/MASTER.md) (a component of Onboarding). Person, roles, credentials, documents after hand-off → [`../people/MASTER.md`](../people/MASTER.md). Permissions → [`../rbac/MASTER.md`](../rbac/MASTER.md). Open work → root `TODO.md` only.

---

## 1. Owner rules (2026-11-16)

0. **HARD AND FAST RULE (owner 2026-11-20; same in Combined and Segmented mode).** **No one reaches People until the application is finished.** A Person row is created only by the **final approval**, never earlier (no early "setup" Person, not when an admin opens or reviews the application).
   - **A role must be assigned.** Without an assigned role the application cannot be approved or move to the next step.
   - **Combined mode:** the hiring admin does everything in Onboarding, going through the **hiring stages below** (at least two clicks: approve the application, then final approval after the signed offer). The final approval moves the person to People as **ACTIVE** with the assigned role.
   - **Segmented mode:** the hiring admin only checks the application and clicks **Approve**. **Nothing goes to People on that click** and no Person exists. The application moves to HR. On the People page (which is the HR page for now) it is **not** listed under All users: it appears under a **New hire** menu with a card "waiting for HR". A different HR admin finishes the work there through the **hiring stages below**: approves the application (draft), compensation, Send offer, and other authorized hiring requirements (asset/device processes remain separate; truck/trailer allocation is Dispatch work after signed agreement and final hire, per owner correction below). When the HR admin gives the **final approval**, the person becomes part of People as **ACTIVE** with the assigned role and disappears from New hire. The application stays in Onboarding as **history** (locked).
   - **Hiring stages (owner 2026-12-02, names refined 2026-12-03 from the GPT review the owner agreed; cherry-picked from Frappe HR job offer / employee onboarding and Odoo "Contract Signed" = hired). Same workflow in Combined and Segmented — only the responsible admin changes (replaces "one click, final").**
     1. **Application received** — the applicant submits the role-specific application.
     2. **Screening completed** — the hiring admin **recommends** the applicant (a suggestion, not an approval).
     3. **Application approved** — HR (the second eye) approves and authorizes compensation preparation. Still a **draft**: no Person. This **opens the compensation form** (owner choice B).
     4. **Offer prepared** — HR fills employment terms, rates, deductions and conditions.
     5. **Offer sent** — one web page goes to the person with **three separate documents**: the **employment or service agreement** (to sign), the **tax forms** (TD1 federal and provincial), the **direct deposit form**.
     6. **Offer accepted** — the person **signs** the agreement (required). TD1 and bank are **not required** (no TD1 = basic personal amount; no bank = cheque).
     7. **Final approval — Hired** — only after the signature and any items the company marked required before final. Creates the Person, the employment record, the Employee ID and the approved compensation.
   - **Offer statuses:** Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded. HR can **withdraw** a sent offer, revise the terms and send a **new** offer (the old one becomes Superseded) — e.g. the driver asks for $0.65 instead of $0.60. **A declined offer does not reject the application.**
   - **Each stage checks only what it needs to move on:**

     | Information | Application approved | Offer sent | Final — Hired |
     |---|---|---|---|
     | Identity | Required | — | Verified |
     | Occupational role, pay type (driver type / employee) | Required | — | — |
     | Rates, pay frequency, deductions, start date | — | Required | Signed / confirmed |
     | Signed agreement | — | — | Required |
     | Bank | Optional | Optional | Optional |
     | TD1 | — | Requested | Basic amount if not returned |
     | Equipment, training, safety clearance | — | — | Separate operational process |

   - **Owner correction 2026-12-06 ([owner correction](../owner_instructions/2026-12-06-dispatch-dedicated-equipment-after-hire.md)):** no truck-number selector or equipment allocation in HR or Onboarding. HR completes the application, agreed employment package, signature and final approval; Dispatch then allocates dedicated truck and trailer as appropriate, using the existing equipment authority (see [Load/Trip MASTER §10](../load_trip/MASTER.md)). Earlier optional truck allocation at onboarding is superseded. Do not create an early Person, reserve a truck in hiring terms, or bypass signature/eligibility. The missing offer/signature workflow remains separate and is not implemented in D01.1.
   - **Hired is not ready to work.** After final approval the person is **Hired**; then **Awaiting start** (start date not reached), **Not ready for work** (operational requirements missing: equipment, training, safety clearance, computer, login) or **Ready for work** (start date reached and requirements met). Hiring, system access and operational eligibility stay separate (see item 6). Dispatch assigns loads only to Ready for work.
   - The application form asks only the basics; bank fields exist there but are optional.
   - **Known bug (owner 2026-11-20):** the small compensation that exists is not shown anywhere, neither in Onboarding nor in People.

1. **One onboarding for all 8 roles** (`DRIVER`, `DISPATCHER`, `HR`, `MECHANIC`, `PAYROLL`, `SAFETY`, `OFFICE_ADMIN`, `OTHER`). Every rule in this file applies to every role; no role shapes the workflow. Owner-operator is **not** a role (it is `employment_relationship_type` on `people`).
2. **Combined mode (small company):** everything is done in Onboarding by one admin, through the same hiring stages (§1.0): approve the application, compensation and Send offer, then the **final** approval moves the applicant to People as ACTIVE.
3. **Segmented mode:** the hiring manager **screens** the application in Onboarding (first approval = screening only; nothing goes to People). The application then waits for HR under **New hire** on the People page (it is an application there, not a Person, and not in All users). **HR gives the final approval from the People page**; only then does a Person exist (see §1.0).
4. **People is a directory** (like Azure AD). There is **no separate HR page**: for now the People page **is** the HR page (the New hire menu lives there). The People page is dynamic: each section (compensation, payroll, documents, …) shows only if the user's RBAC permission allows it.
5. **Employee ID** is given **once, at the final approval, for every role** — the one exception is the **company owner**, who gets the first Employee ID (**E300**) at signup with job role `DIRECTOR` ([People MASTER](../people/MASTER.md) `person_roles`) (Combined: Onboarding approval; Segmented: HR approval on People). IDs carry a series letter, **E** (company employee) or **O** (Driver Inc. and owner-operator), and **all series share one running counter** ([People MASTER §1A item 4](../people/MASTER.md)). Never reused or changed on rehire. Temporary-access people (People MASTER §3A) never get one.
6. Final approval is required to be hired, but it does not by itself make a person dispatchable, paid or logged in; each module keeps its own checks. A Segmented applicant who is only screened is **not** hired and is **not** in People.
7. **Application type = application workflow, not occupational role.** Owner correction 2026-12-06 ([owner instruction](../owner_instructions/2026-12-06-owner-operator-application-invite.md)): add **Owner-Operator** immediately below **Driver** on the existing invitation screen. Driver track covers Company Driver and Driver Inc.; Owner-Operator has its own conditional application track (`OWNER_OPERATOR`) for business, equipment and compliance information. One shared invite/token, application record, conditional section engine, save/submit/review/approval workflow; no separate application per occupation. Review displays only applicable fields. Owner-Operator is not a job role; preserve existing occupational roles and employment classifications. **Superseded by the 2026-12-07 build below.** *(Earlier note: invite screen only:)* `OWNER_OPERATOR` is in `APPLICATION_TYPES` and listed right below Driver, but disabled ("not available yet"), and the invite API refuses it (`APPLICATION_TYPES_INVITE_BLOCKED`); `JOB_ROLE_CODES` is now its own explicit list (the 8 original roles + DIRECTOR), so adding a type never creates a role, and an OO invite would carry no `requested_role_code`. Not built: the OO form, its validation, approval and documents. Every `_require_driver_workflow` / `_is_driver_workflow_application` branch in `application_onboarding.py` refuses or skips an OO application (safe default: nothing DRIVER-only is bypassed). Company and minimal equipment fields are approved in §1.7A; non-driving owner role handling remains open. Do not send a live OO applicant into the generic contact-only fallback. Existing driver applications and history are unchanged.
**7A. Approved company and OO equipment intake (2026-12-06, [owner instruction](../owner_instructions/2026-12-06-oo-application-company-equipment-fields.md); implementation pending).** Extend the existing application only: keep layout, sequence, DL parser, personal details, driving sections, documents and lifecycle; do not create a new OO wizard. Reuse existing `corporation_legal_name`, `business_number`, `hst_number` for Driver Inc. and OO. Company name required, BN/HST optional. Hide company section for Company Driver. New OO track uses existing driving application layout, not the generic contact-only fallback; preserve applicable driver checks and historical applications. Non-driving OO role handling remains a separate decision.

| OO equipment intake | Truck | Trailer (if supplied) |
|---|---|---|
| Year | Required | Required |
| Make | Required | Required |
| Model | Required | Required |
| Current mileage with explicit KM/Miles | Required | — |
| Registration upload | Optional | Optional |
| Annual safety inspection upload | Optional | Optional |
| Emissions certificate upload | Optional | — |

Ask truck only or truck and trailer; no trailer requirement for truck only. Use existing Asset AI registration parser where supported; manual entry always works, applicant verifies extracted values. No invented values, no applicant unit numbers, no mandatory VIN/plate or additional mandatory equipment fields. Missing optional uploads never block submission. Secure application-scoped uploads and frozen submitted evidence; no automatic asset creation. Full registration, bill of sale, plate/registered owner details, company-provided operating insurance and authorities, inspection/emissions compliance and internal unit numbering are handled later in Assets/Safety. Dispatch allocation remains after signed agreement, final hire and operational clearance. No change to Payroll, Dispatch, occupational roles or asset schema. Controlled Demo intake testing only; retain live invite gate until complete safe release is approved. Inspect DRIVER-only gates and existing data/validation consumers before changes; no blanket bypass. Portal, multi-unit intake, non-driving OO workflow, signature implementation, and asset promotion remain outside this slice.

8. **Compensation storage (owner 2026-11-18; storage activated 2026-11-20):** the compensation tables (`payees`, `compensation_profiles`, revision `pc01_payee_compensation`) are live on demo since 2026-11-20. With the tables present, compensation is required at final approval (§1.9). The old exception still applies only to a company database that has not been migrated yet: there an absent saved compensation record does not block final approval, and the terms stay on the application and in the hire packet.
9. **Employment type and compensation at hiring (owner correction 2026-11-21):** Application type, occupational role (`person_roles`), RBAC role and hiring relationship are separate. **Three existing employment relationships remain:** Company driver, Driver incorporated / LLC, Owner-operator incorporated (owner 2026-12-02; full rule in [People MASTER §1A item 2](../people/MASTER.md)). Per §1.7 owner correction 2026-12-06, new Driver invitations cover Company Driver / Driver Inc.; Owner-Operator invitations use the OO track. HR confirms the agreed relationship at review; existing applications are not reclassified. Any cross-track correction workflow needs review before implementation. Other roles: Company or Owner-Operator. Staffing and a separate Contractor kind are **not options**. Stored values: `people.employment_relationship_type` = `employee` / `driver_inc` / `owner_operator`; payee worker type = `EMPLOYEE` / `DRIVER_INC` / `OWNER_OPERATOR`. The approved pay terms record their **currency** (`CAD` or `USD`). The final approver (Combined: Onboarding; Segmented: HR in People → New hire) confirms the relationship (for drivers: the applicant's pick, changeable) and chooses compensation method and agreed rate. **Company methods:** per mile, hourly, yearly salary. **Owner-Operator methods:** per mile or **Company Commission (%)** — the one percentage the company keeps of the load's customer rate. No flat-per-load, hybrid, or separate dispatch/company fee. No method is preselected by job role. **Driver details** (kind of driving, single or team) apply when the person drives; the current code asks these on the DRIVER compensation step. OO equipment intake, including whether a trailer is supplied, is specified in §1.7A; Dispatch allocation remains post-hire. Final approval locks the application and approved agreement; later authorized changes are effective-dated in People. The single compensation design is in [Payroll MASTER §3A](../payroll_settlements/MASTER.md).
10. **Owner-operator fuel discount at hiring (owner decision 2026-11-18):** For an applicant classified as an owner-operator, the hiring administrator must be able to select how that Person's fuel charge is priced using the **four options defined only in [Fuel MASTER §3.C](../fuel/MASTER.md)**. The option is chosen during hiring in Onboarding (Combined mode); HR confirms/selects it from People at final approval in Segmented mode and can change it later with effective dates. This is separate from compensation method and rate. After final approval, the application is locked historical evidence, not edited by later changes. **Built:** the choice is on the compensation step's Fuel line (Onboarding application page and People → New hire) and in People for authorized HR; it is stored in `fuel_oo_pricing_rules` (effective-dated, keyed by the payee) when the person is approved.
11. **Owner-operator truck versus hired driver (owner decision 2026-11-18; toll payer clarified 2026-11-21):** The driver operating a truck and the owner-operator receiving its settlement can be different People. Driver compensation is independent of truck ownership. The truck's eligible operating expenses and any hired-driver pay cost are future Payroll/Settlement concerns, **not Onboarding calculations**. **Tolls specifically follow the Company/Owner-Operator payer agreed at hiring**, so company-paid tolls are not owner-operator deductions. Company, leased and rental Fleet units have company-paid operating costs. Do not implement hired-driver settlement, deductions, or an owner portal from this Onboarding rule; see Payroll MASTER §1–2 and §3B.
12. **Owner-operator deduction agreement at final hiring approval (owner correction 2026-11-21; **terms capture BUILT 2026-12-05**, Payroll processing NOT BUILT):** This screen **captures agreed terms, not a payslip**. A compact Company/Owner-Operator payer choice on each relevant line, with agreed amounts/periods when appropriate; no amount at hiring for tolls, plates or IFTA. **Tolls:** Owner-Operator → actual verified charges from Tolls to Payroll on the pay cycle; Company → no owner deduction or other action here. **IFTA:** only choose who pays; owner-paid actual quarterly amounts are handled by Payroll after filing, company-paid amounts by the company. Use **Company Commission (%)** as the only commission/dispatch/company-fee term (percentage of the load's customer rate), never double-charge it. No cash-advance line; Fuel handles its transactions. Keep escrow as an agreement term. Trailer rent and hired-driver costs remain deferred. **All payout calculations, negative settlements, carry-forward and posting belong to Payroll, not hiring.** Recurring schedule definitions, employee terms and signed agreement rules are linked from [Payroll MASTER §3B–§3F](../payroll_settlements/MASTER.md). Mockup: `docs/application_onboarding/compensation_mockup.html`. Built: the compensation step records each payer choice, amount and escrow term and approval keeps them in `compensation_profiles.agreed_terms`. Payroll does not read them yet; no deduction is processed.

---

### Owner rules 2026-12-03 (hiring edge cases)
- **Invites are sent by email only.** No phone/SMS invites (cost and spam). Phone may be collected as a contact field, never as the way to invite or to identify a duplicate.
- **Employee ID gaps are acceptable only when approval fails at the final save**, never because of a validation failure.

## 2. Built flow (code today)

Routes: `app/routers/application_onboarding.py` (`/api/v1/application-onboarding`) and `app/routers/application_onboarding_admin.py` (`/api/v1/admin/onboarding`). Every admin route needs tenant admin (`require_tenant_admin`).

1. **Invite:** admin checks the email (`invite-check`) and creates a link (`invite-link`, valid 60 days, only the hash is stored). `resend-link` issues a new one; links are revoked at approval.
2. **Applicant:** fills the form (`applicant/application`, `intake`, `reset`) and uploads documents (`document-upload`); a licence goes through the DL Parser. Status `DRAFT`.
3. **Submit** → `SUBMITTED`.
4. **Review:** admin opens the application (`mark-admin-review-engaged`), corrects fields (`review-fields`, every change audited in `intake_review_audit`), accepts documents (`documents/accept`), uploads on the applicant's behalf, requests missing documents (`request-documents`).
5. **Hiring stages and the compensation step** (§1.0; both modes). Stages 1–4 and 7 are built; **5 Offer sent and 6 Offer accepted are not built** (no offer page or signature). **Recommend** (`POST …/recommend`) → **Approve application** (`POST …/approve-application`, still no Person) opens **Step 5 — Compensation** (`GET/PUT …/hiring-terms`, `app/services/hiring_terms.py`, mockup `compensation_mockup.html`): pay type, driver details (DRIVER only), pay method, rates and currency, hire and start date, pay schedule, employee rules, pay-to, escrow, owner-operator deductions. There is no Configure tab and no Employment, Driver Setup or Compensation Setup card. The terms are saved on the application (`intake_payload.setup_terms`); when nothing is missing the same save writes `setup_employment`, `setup_work_details` and `setup_compensation`, which the approval applies to the new Person (`app/services/person_application_setup.py`). **Save vs final approval (owner 2026-11-20):** Save never blocks. Only the final approval checks that everything required is filled and refuses, listing what is missing. Every owner-operator expense line needs **Company or Owner-operator** (escrow, all drivers: **No escrow or Escrow**); nothing is selected by default and a blank line is listed.
6. **Final approval** (§3) or **reject** (`reject`, `reject-again`). **Combined:** `POST …/approve` is final. **Segmented:** the hiring admin's `POST …/approve` is screening only (status stays `SUBMITTED`, lane `hr_payroll`, `screening_approved` event in `intake_review_audit`, no Person, applicant links revoked); the application then shows under People → New hire (`GET …/applications?status=SUBMITTED&lane=hr_payroll`), where HR approves the application, completes the compensation step and gives the final approval (`POST …/hr-approve`). Both final approvals run the transaction below, make the Person ACTIVE and complete onboarding (lane `complete`, status `APPROVED`, locked). Finished applications are under the **History** tab (`include_complete=true`). `approve` after screening returns `409 waiting_for_hr`; `hr-approve` before screening returns `409 not_screened`.
7. **No further step:** the final approval completes onboarding in both modes.

- `status`: `DRAFT → SUBMITTED → APPROVED | REJECTED`.
- `setup_status`: `pending → complete` at the final approval. `current_workflow_lane` is a queue hint only.
- Mode setting: `person_setup_ui_mode` (platform DB), `combined` (default) or `segmented`.

---

## 3. Approval transaction (Onboarding → People)

One transaction, all or nothing:

0. **Refuse unless a role is assigned** (§1.0).
1. Create the Person as **ACTIVE** (or, for a rehire, reactivate the same row), at **final** approval only (§1.0). Never match by email alone.
2. Add / reactivate the `person_roles` row for the assigned role (`requested_role_code`), active from this moment.
3. Copy every uploaded file to People storage (`people_documents`); any failure aborts (`409 approval_document_copy_failed`).
4. Write the `people` fields (field map below).
5. Insert `people_hire_packets` (full intake + docs; tax ID last4/type/country only).
6. Set the application `APPROVED` (idempotent); revoke applicant links; delete staging files after commit.

After approval:

- **Owner target:** after **final hiring approval** (Onboarding in Combined mode; HR in People in Segmented mode), the application and its approved compensation snapshot are immutable historical evidence. Subsequent compensation changes belong to the Person's effective-dated records in People, never to Onboarding.
- **Code today:** the application is locked at the existing `APPROVED` status (`409 application_locked` on every write), including before the missing Segmented HR-final step is built (see §4). Do not mistake that current behavior for the target two-stage approval design.
- **No sync either way.** Changes to People or future Payroll records never rewrite the application.
- New documents are requested from People (`POST /api/v1/people/{id}/request-documents`); the old accepted file stays current until the new one is accepted.
- Onboarding owns `person_applications` until approval; People owns everything after.

**Field map:** names, DOB, sex, height, nationality, email → `people`; JSON `phone` → `mobile_phone` (`home_phone`/`work_phone` only if present); address → `people` (`postal_code` absorbs zip); emergency contact → `people`; tax ID columns → `people`; work single-values and hire/term → `people`; `requested_role_code` → `person_roles`; licence / medical → `person_credentials`; uploaded files → `people_documents`; `jobs[]` → `employment_history`; `refs[]` → `personal_references`; consents → `agree_*`.

---

## 4. Code vs owner rules (gaps, tracked in `TODO.md`)

0. **Person created before final approval (violates §1.0): FIXED (2026-11-20), both modes.** Review no longer creates a Person; only the final approval (Combined `approve`, Segmented `hr-approve`) creates it and refuses with `409 role_required` when no role is set. Seen on demo: application #3 (SUBMITTED, never approved) became Person 5, ACTIVE, no Employee ID, and was dispatchable (created by the old early-Person code); that row is still there.
0a. **Segmented New hire** (People → New hire list, Open, Approve) is **built (2026-11-20)**. Still open: compensation saved today is not displayed anywhere (owner 2026-11-20, known bug); deduction terms are captured on the compensation step but not processed; other asset/device processes remain open; truck/trailer allocation is explicitly outside HR (Dispatch after signed agreement and final hire, owner 2026-12-06).
1. **Combined is not final at approval: FIXED (2026-11-20).** HR's Approve (Segmented) is also final and completes onboarding.
2. **Segmented HR final approval: BUILT (2026-11-20)** (`hr-approve`); it saves the HR user and time (`approved_by_user_id`, `approved_at`); the screening user and time are in the `screening_approved` audit event. Not enforced that HR differs from the hiring admin.
3. **Employee ID: FIXED (2026-11-20).** Minted once, at the **final** approval, for every application type (Combined `approve`, Segmented `hr-approve`); the employment type no longer decides eligibility.
4. **Screened-only people get operational access:** e.g. dispatch eligibility accepts any `APPROVED` application (People MASTER §4).
5. **Only the Driver form is built:** the 7 other existing application types are shown disabled in the invite screen (the backend accepts them). Owner-Operator is a newly approved ninth invitation type: shown in the invite screen but disabled and refused by the API until its form is built (2026-12-07). Code review must separate APPLICATION_TYPES from JOB_ROLE_CODES and inspect DRIVER-only frontend/backend validation and materialization gates before enabling the OO track. Compensation, employment type and Employee ID now work for any type; their forms and document requirements come later.
6. **People page is not permission-driven:** it shows every section to anyone who can open it. (The compensation section no longer requires an active driver.)
7. ~~Approval blocked by compensation~~ **Resolved (2026-11-20):** the compensation tables exist, compensation saves on the application and is applied at final approval for every application type.

---

## 5. Future: one onboarding engine for every role (design, not built)

- One engine for every person and every role.
- Keep separate: **role** (`person_roles`), **application type** (which form), **employment relationship** (on `people`), **pay classification** (`Payee.worker_type`, Payroll), **work scope** (local, cross-border, yard…), **jurisdiction**.
- A person can hold several roles; requirements are the union (e.g. Dispatcher + Safety). Employment relationship adds requirements (e.g. owner-operator adds business, insurance, contract, equipment). Changing role or relationship never creates a new Person.
- Requirements are definitions with explicit applicability rules (role, scope, jurisdiction, relationship, policy profile); what applied is frozen per application.
- Evidence and requirements are many-to-many; one document can satisfy several requirements or several people.
- Readiness has separate axes (person, business/relationship, equipment); each module decides what it needs.
- Reuse the existing document-request flow; no upload subsystem per role.
- Each credential or test is its own requirement (e.g. mechanic certificate, forklift, licence, medical). An address on a credential is evidence, not the People contact address. SIN is collected at the payroll stage under stricter RBAC.
- Before any schema: a foundation report that reconciles with existing `people`, `person_credentials`, `Payee`, trucks/trailers and Dispatch.

---

## 6. Not decided

- Which requirements/documents each role needs.
- How existing People are recognised as hired at cut-over (no invented dates or actors).
- Owner-Operator gets its own application type in the shared engine (decided 2026-12-06, §1.7); company and minimal equipment fields approved in §1.7A; implementation validation and cross-track corrections remain open.

## Approve check — Fix / Ignore / Request (owner decision 2026-12-02; NOT BUILT, work-order item 8)

When HR clicks **Approve**, the app checks everything **first** (before any Employee ID is taken or any document copied) and shows **one list** of what is missing. Approval must be relaxed but proactive: a hire is never halted for a small thing.

> **Decided (owner, 2026-12-03):** the hiring stages in §1.0 require complete compensation before the final approval, so compensation (pay frequency, rates, deductions) is **must fix**. Until the 8b screen exists, a missing emergency contact or a requested document not uploaded does not refuse approval; the audit row records it as auto-ignored "pre-8b".

- **Must fix** — HR must fill it on the spot; it cannot be ignored or requested from the applicant: job role, employment kind (applicable to the approved application track, §1.7 and People MASTER §1A item 2; existing historical applications retain their terms), first and last name, email, possible duplicate person, compensation (pay frequency, rates, deductions).
- **Ignore allowed** — approve anyway; the gap is recorded (audit) and the Person shows **incomplete** in People: optional details (e.g. emergency contact).
- **Ignore or Request** — documents (licence, SIN form…): request sends the applicant an email for the missing item; shown as missing on the Person.

The list on screen offers per line: **Fix** (fill the field there), **Ignore**, **Request** (where allowed). Approval completes once every must-fix line is filled.

### 1.7B Owner-Operator application built (2026-12-07, [owner instruction](../owner_instructions/2026-12-07-owner-operator-implementation-approved.md); owner acceptance pending)
- Classification: application type `OWNER_OPERATOR`, requested role `DRIVER` (set server-side at invite), employment relationship `owner_operator`, payee worker type `OWNER_OPERATOR`. `DRIVING_APPLICATION_TYPES = {DRIVER, OWNER_OPERATOR}` is the one gate for the driving form (DL capture, files, documents, licence guard, driver-role materialisation); each former DRIVER-only check was reviewed individually and generalised, none bypassed. Non-driving owner-operators remain future work.
- Applicant form: the existing driving application plus a conditional "Company Information" (legal name required; BN/HST optional), "Your Truck" (year, make, model, current mileage + KM/Miles, optional annual safety inspection and emissions certificate) and "Trailer" (supplying yes/no, then year/make/model). Truck number and plate are not asked. Optional registration upload (truck/trailer) calls the Asset AI reader through the token-scoped `POST /applicant/application/registration-read` (6 per application per hour, plus the existing per-company limit); suggestions only, applicant edits, nothing is saved to Fleet.
- Storage: intake JSON only (`equipment_*` keys, frozen into the submitted snapshot). Controlled document slots (`app/constants/equipment_documents.py`): truck/trailer registration, annual safety inspection, truck emissions certificate. Bill of sale is a controlled type but not collected on this form. Files stay with the application (promoted to durable storage at approval, never copied to People documents).
- Hiring: the trailer answer is captured once and prefills `own_trailer`; the company name is required for owner-operator pay; at final approval the corporation fields reach the Payee (as for Driver Inc.).
- Assets: approved applications' equipment is offered as a prefill on the Add Truck form (`GET /trucks/application-equipment`, read-only, not limited to people without assets). Staff review and save through the normal create flow (existing VIN/ownership validation). **No asset is created automatically and nothing is allocated to Dispatch.**
- Mileage: Fleet odometer is kilometres. The applicant's original value and unit stay in the snapshot; conversion (1 mi = 1.609344 km, rounded) happens only at the Assets prefill. Existing non-null odometers are not reinterpreted. Schema dependency: Fleet stores no odometer unit, so km is enforced by labels and conversion, not by data.
- Gap kept visible: the signature workflow for the signed agreement is not built; nothing here claims signed-agreement clearance.

### 1.7C Acceptance follow-ups (2026-12-07, [owner instruction](../owner_instructions/2026-12-07-owner-operator-remaining-acceptance.md))
- **Release control:** Owner-Operator invitations are accepted only for tenants listed in `OWNER_OPERATOR_INVITE_TENANT_SLUGS` (default `demo`; `*` = everyone). Any other company gets 403 "not enabled for this company yet" until the owner accepts the feature for production.
- **Reopening a submitted link:** an approved application's link answers 410 with "Your application was submitted and has already been processed. No further action is needed from you." (the page shows it under "Application Submitted"); rejected ones keep "This application is closed." The application stays locked for editing.
- **Equipment files to Fleet:** `POST /trucks/{id}/documents/from-application` and `/trailers/{id}/documents/from-application` copy an approved Owner-Operator application's equipment file (registration, annual safety inspection, emissions certificate) into `fleet_documents` without re-uploading. The unit's owner must be the application's person. The application copy stays as evidence.
- **Odometer input:** NaN, Infinity, negative and over-5,000,000 km values are refused at submit.

### Fleet handoff — New Assets design checkpoint (2026-12-06 Toronto)
After final approval, submitted OO equipment is available to Assets for staff registration. The owner approved a small New Assets pending-registration box in Fleet (not built); see [Fleet documentation](../assets_fleet/README.md) and [owner instruction](../owner_instructions/2026-12-06-fleet-new-assets-pending-registration.md). Onboarding retains submitted evidence, Fleet owns registration, Dispatch owns operational assignment. No automatic asset creation, separate inventory, schema change or implementation authorized by this design checkpoint.

### 1.7D Licence promotion and date handling (2026-12-07, [owner instruction](../owner_instructions/2026-12-07-licence-promotion-and-roster-dates.md))
- **Final approval promotes the licence once.** On the SUBMITTED to APPROVED transition the approval calls the existing `apply_credentials_from_intake` with the live (HR-corrected) intake; it writes `person_credentials` (one current CDL, DOT medical) in the same transaction. The frozen `intake_submitted_snapshot` is never rewritten. `promote_intake_on_approve` stays False (it would repeat other promotions).
- **Licence dates are checked at approval** (`approve_check`, MUST_FIX): a date that is not a date, an issue date in the future, an issue date after the expiry date. HR corrects them through the existing review corrections. An already-expired licence is not blocked here (owner decision pending).
- **Roster/driver output returns stored dates exactly.** The old clamp of future dates to today in `app/schemas/driver.py` is gone; "not in the future" is now an input rule on `DriverCreate` only. Consumers: `/people-roster`, the dashboard roster (`DriverListOut`); `DriverOut` is used only by tests.
