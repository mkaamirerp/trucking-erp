# Onboarding — MASTER

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Five Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** Onboarding & HR are ONE functional owner of hiring approval, current and historical Employment, compensation agreements, pay schedule/holds and employment lifecycle. Combined approval is final hire; segmented initial screening is not final hire, HR final approval assigns Employee ID and creates active Person. Preserve reviewed terms and snapshot, ensure ordering cannot overwrite approver settings (AGY P1-01), prevent approved application compensation edits (P1-04), and verify duplicate identities, audit and document rollback (P1-07/09). Unified Employment table remains proposed/not built.


> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)

**Status:** owner rules locked 2026-11-16; **hard rule §1.0 added 2026-11-20 (overrides every other line in this file and in other docs)**. Merged from `Onboarding_Rules.md` and `people_driver/UNIVERSAL_PEOPLE_HIRING_ARCHITECTURE_2026-11-09.md` (both deleted; in git history) and People MASTER §3 (moved here). "Code today" lines checked against `people-slice-1`.

**Scope:** the application workflow, hiring approvals, applicant documents, the application lifecycle and the hand-off into People.
**Not here:** licence capture and decoding → [`../dl_parser/MASTER.md`](../dl_parser/MASTER.md) (a component of Onboarding). Person, roles, credentials, documents after hand-off → [`../people/MASTER.md`](../people/MASTER.md). Permissions → [`../rbac/MASTER.md`](../rbac/MASTER.md). Open work → root `TODO.md` only.

---

## 1. Owner rules (2026-11-16)

0. **HARD AND FAST RULE (owner 2026-11-20; same in Combined and Segmented mode).** **No one reaches People until the application is finished.** A Person row is created only by the **final approval**, never earlier (no early "setup" Person, not when an admin opens or reviews the application).
   - **A role must be assigned.** Without an assigned role the application cannot be approved or move to the next step.
   - **Combined mode:** the hiring admin does everything in Onboarding and clicks **Approve**. That one click is final: the person moves to People as **ACTIVE** with the assigned role. No second button.
   - **Segmented mode:** the hiring admin only checks the application and clicks **Approve**. **Nothing goes to People on that click** and no Person exists. The application moves to HR. On the People page (which is the HR page for now) it is **not** listed under All users: it appears under a **New hire** menu with a card "waiting for HR". A different HR admin finishes the work there: compensation method and rate, **deductions**, and what is **assigned** (ELD, truck, trailer, computer, or any other device; assets and compensation are still being worked on). When the HR admin clicks **Approve**, the person becomes part of People as **ACTIVE** with the assigned role and disappears from New hire. The application stays in Onboarding as **history** (locked).
   - **Known bug (owner 2026-11-20):** the small compensation that exists is not shown anywhere, neither in Onboarding nor in People.

1. **One onboarding for all 8 roles** (`DRIVER`, `DISPATCHER`, `HR`, `MECHANIC`, `PAYROLL`, `SAFETY`, `OFFICE_ADMIN`, `OTHER`). Every rule in this file applies to every role; no role shapes the workflow. Owner-operator is **not** a role (it is `employment_relationship_type` on `people`).
2. **Combined mode (small company):** everything is done in Onboarding. The one approval there is **final**: the applicant is hired and moves to People as ACTIVE (see §1.0). No second button.
3. **Segmented mode:** the hiring manager **screens** the application in Onboarding (first approval = screening only; nothing goes to People). The application then waits for HR under **New hire** on the People page (it is an application there, not a Person, and not in All users). **HR gives the final approval from the People page**; only then does a Person exist (see §1.0).
4. **People is a directory** (like Azure AD). There is **no separate HR page**: for now the People page **is** the HR page (the New hire menu lives there). The People page is dynamic: each section (compensation, payroll, documents, …) shows only if the user's RBAC permission allows it.
5. **Employee ID** is given **once, at the final approval, for every role** — the one exception is the **company owner**, who gets the first Employee ID (300) at signup with job role `DIRECTOR` ([People MASTER](../people/MASTER.md) `person_roles`) (Combined: Onboarding approval; Segmented: HR approval on People). Never reused or changed on rehire. Temporary-access people (People MASTER §3A) never get one.
6. Final approval is required to be hired, but it does not by itself make a person dispatchable, paid or logged in; each module keeps its own checks. A Segmented applicant who is only screened is **not** hired and is **not** in People.
7. **Application type = role form.** When generating the invite link, the admin picks the application type (role). The applicant fills only what that role needs (a dispatcher is not asked for CVOR, abstract and other driver documents), and the review page shows only what the applicant was asked to fill. Today only `DRIVER` is built; the other role forms come later.
8. **Compensation storage (owner 2026-11-18; storage activated 2026-11-20):** the compensation tables (`payees`, `compensation_profiles`, revision `pc01_payee_compensation`) are live on demo since 2026-11-20. With the tables present, compensation is required at final approval (§1.9). The old exception still applies only to a company database that has not been migrated yet: there an absent saved compensation record does not block final approval, and the terms stay on the application and in the hire packet.
9. **Employment type and compensation at hiring (owner 2026-11-20):** application type (which form), job role (`person_roles`), RBAC role (software access) and employment type are four different things. When the application arrives the final approver picks the **employment type** — **four kinds (owner 2026-11-20): Company, Owner-operator, Staffing, Contractor**; Staffing and Contractor details come later; today the code knows only `company_driver` / `owner_operator` (TODO.md) — (Combined: hiring admin in Onboarding; Segmented: HR in People → New hire). It applies to every application type, is saved with the application and written to `people.employment_relationship_type` at final approval, and decides the worker type of the payee. The same approver then fills the compensation fields that apply to this hire (all methods are available; nothing is preselected by role) and, for the **Driver** form only, Driver Setup. Nothing depends on the Driver job role or on Driver Setup. At **final** approval the application and its approved compensation snapshot become locked historical evidence. Later authorized HR/Payroll compensation changes use effective-dated People-linked records and never alter the original application. The single compensation model is defined only in [Payroll MASTER §3A](../payroll_settlements/MASTER.md).
10. **Owner-operator fuel discount at hiring (owner decision 2026-11-18):** For an applicant classified as an owner-operator, the hiring administrator must be able to select how that Person's fuel charge is priced using the **four options defined only in [Fuel MASTER §3.C](../fuel/MASTER.md)**. The option is chosen during hiring in Onboarding (Combined mode); HR confirms/selects it from People at final approval in Segmented mode and can change it later with effective dates. This is separate from compensation method and rate. After final approval, the application is locked historical evidence, not edited by later changes. **Built 2026-11-20:** the selector is on the Employment card (Onboarding application page and People → New hire) and in People for authorized HR; it is stored in `fuel_oo_pricing_rules` (effective-dated, keyed by the payee) when the person is approved.
11. **Owner-operator truck versus hired driver (owner decision 2026-11-18):** Onboarding/HR establishes who is hired as an owner-operator and who is hired as a driver. A hired driver may operate a truck belonging to another owner-operator without becoming that truck's owner. The driver's approved compensation remains their own; the **owner-operator truck's operating expenses and the hired driver's pay cost are deducted from the owner's settlement**. Truck ownership/Fleet classification and assignments are effective-dated and must not rewrite history. **Company, leased and rental** trucks have company-paid operating expenses regardless of legal title; separate lease/rental provider payments do not alter the hired Person's approved compensation. The future owner-operator portal/payment flow is defined in [Payroll MASTER §2](../payroll_settlements/MASTER.md); no new Onboarding screen, code or payment flow is authorized by this rule.
12. **Owner-operator deduction agreement at final hiring approval (owner design 2026-11-20; NOT BUILT):** Use a compact agreement table in the existing Configure / People → New hire setup, not large cards. What each line captures (payer, amount and period, or actual charges) is defined only in [Payroll MASTER §3B](../payroll_settlements/MASTER.md). Keep dispatch commission and fuel/DEF as separately governed in Payroll and Fuel; do not double-charge commission. **Exclude cash advance from this hiring form.** Hired-driver cost setup and other expenses are deferred. The sole authoritative list, unresolved precedences, and design-only boundary are in [Payroll MASTER §3B](../payroll_settlements/MASTER.md). **No deduction processing is implemented by this decision.** How a recurring amount (e.g. insurance $1,500 per month) becomes per-pay deductions is defined only in [Payroll MASTER §3C](../payroll_settlements/MASTER.md). Pay frequency, payday and hold set in the same compensation step are defined only in [Payroll MASTER §3D](../payroll_settlements/MASTER.md). Employee source deductions, vacation pay and overtime: [§3E](../payroll_settlements/MASTER.md). Signed compensation agreement PDF: [§3F](../payroll_settlements/MASTER.md). Mockup with all rules: `docs/application_onboarding/compensation_mockup.html`.

---

## 2. Built flow (code today)

Routes: `app/routers/application_onboarding.py` (`/api/v1/application-onboarding`) and `app/routers/application_onboarding_admin.py` (`/api/v1/admin/onboarding`). Every admin route needs tenant admin (`require_tenant_admin`).

1. **Invite:** admin checks the email (`invite-check`) and creates a link (`invite-link`, valid 60 days, only the hash is stored). `resend-link` issues a new one; links are revoked at approval.
2. **Applicant:** fills the form (`applicant/application`, `intake`, `reset`) and uploads documents (`document-upload`); a licence goes through the DL Parser. Status `DRAFT`.
3. **Submit** → `SUBMITTED`.
4. **Review:** admin opens the application (`mark-admin-review-engaged`), corrects fields (`review-fields`, every change audited in `intake_review_audit`), accepts documents (`documents/accept`), uploads on the applicant's behalf, requests missing documents (`request-documents`).
5. **Setup cards** (Combined: Onboarding Configure tab; Segmented: HR in People → New hire after the hiring admin approved): **Employment** (company driver / owner-operator, plus the four fuel options for an owner-operator), **Driver Setup** (Driver form only) and **Compensation Setup** (every application type). They are saved on the application (`PUT …/setup-employment`, `…/setup-work-details`, `…/compensation-setup`, in `intake_payload`: `setup_employment`, `setup_work_details`, `setup_compensation`); no Person exists until Approve (§1.0). `approve` / `hr-approve` apply them to the new Person (`app/services/person_application_setup.py`) and refuse with 409 until the employment type is picked (and Driver Setup for the Driver form, and compensation when the compensation tables exist). **Save vs Approve (owner 2026-11-20):** Save never blocks — partial setup is saved and the admin can come back to the application later. Only the green **Approve** button checks that everything required is filled (including **hire date** and **start date**, [Payroll MASTER §3D](../payroll_settlements/MASTER.md)) and refuses, listing what is missing. **Expense lines (owner 2026-11-20):** every expense line must have one choice — **Company or Owner-operator** (escrow: **No escrow or Escrow**); **nothing is selected by default**. Save allows blanks; Approve refuses and lists each line with no choice, so no expense lands nowhere. This is an Approve check only — no per-line warning text on the screen.
6. **Approve** (§3) or **reject** (`reject`, `reject-again`). **Combined:** `POST …/approve` is final. **Segmented:** `POST …/approve` is the hiring admin's screening only (status stays `SUBMITTED`, lane `hr_payroll`, `screening_approved` event in `intake_review_audit`, no Person, applicant links revoked); the application then shows under People → New hire (`GET …/applications?status=SUBMITTED&lane=hr_payroll`). HR opens it (Driver Setup and Compensation cards are open to HR at this stage, saved in the application JSON) and clicks Approve there: `POST …/hr-approve` runs the approval transaction below, makes the Person ACTIVE and completes onboarding (lane `complete`, status `APPROVED`, locked). The Onboarding list shows finished ones under the **History** tab (`include_complete=true`). `approve` after screening returns `409 waiting_for_hr`; `hr-approve` before screening returns `409 not_screened`; HR approval is Segmented only.
7. **complete-onboarding:** a separate admin click sets `setup_status = complete`. In **Combined** mode `approve` now completes onboarding itself (`setup_status = complete`, lane complete). The extra click remains only for **Segmented** until HR's final step is built (§4).

- `status`: `DRAFT → SUBMITTED → APPROVED | REJECTED`.
- `setup_status`: `pending → pending_downstream` at approval (both modes) → `complete` at `complete-onboarding`. `current_workflow_lane` is a queue hint only.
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
0a. **Segmented New hire** (People → New hire list, Open, Approve) is **built (2026-11-20)**. Still open: compensation saved today is not displayed anywhere (owner 2026-11-20, known bug); deductions at the HR step are not built; asset assignment (ELD, truck, trailer, devices) at the HR step is still being designed.
1. **Combined is not final at approval: FIXED (2026-11-20).** HR's Approve (Segmented) is also final and completes onboarding.
2. **Segmented HR final approval: BUILT (2026-11-20)** (`hr-approve`); it saves the HR user and time (`approved_by_user_id`, `approved_at`); the screening user and time are in the `screening_approved` audit event. Not enforced that HR differs from the hiring admin.
3. **Employee ID: FIXED (2026-11-20).** Minted once, at the **final** approval, for every application type (Combined `approve`, Segmented `hr-approve`); the employment type no longer decides eligibility.
4. **Screened-only people get operational access:** e.g. dispatch eligibility accepts any `APPROVED` application (People MASTER §4).
5. **Only the Driver form is built:** the 7 other application types are shown disabled in the invite screen (the backend accepts them). Compensation, employment type and Employee ID now work for any type; their forms and document requirements come later.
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
- Whether an employment relationship (e.g. owner-operator) gets its own application type or a template on top of the role's form.
