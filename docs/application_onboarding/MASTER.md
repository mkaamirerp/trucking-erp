# Onboarding — MASTER

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)

**Status:** owner rules locked 2026-11-16. Merged from `Onboarding_Rules.md` and `people_driver/UNIVERSAL_PEOPLE_HIRING_ARCHITECTURE_2026-11-09.md` (both deleted; in git history) and People MASTER §3 (moved here). "Code today" lines checked against `people-slice-1`.

**Scope:** the application workflow, hiring approvals, applicant documents, the application lifecycle and the hand-off into People.
**Not here:** licence capture and decoding → [`../dl_parser/MASTER.md`](../dl_parser/MASTER.md) (a component of Onboarding). Person, roles, credentials, documents after hand-off → [`../people/MASTER.md`](../people/MASTER.md). Permissions → [`../rbac/MASTER.md`](../rbac/MASTER.md). Open work → root `TODO.md` only.

---

## 1. Owner rules (2026-11-16)

1. **One onboarding for all 8 roles** (`DRIVER`, `DISPATCHER`, `HR`, `MECHANIC`, `PAYROLL`, `SAFETY`, `OFFICE_ADMIN`, `OTHER`). Every rule in this file applies to every role; no role shapes the workflow. Owner-operator is **not** a role (it is `employment_relationship_type` on `people`).
2. **Combined mode (small company):** everything is done in Onboarding. The one approval there is **final**: the applicant is hired and moves to People. No second button.
3. **Segmented mode:** the hiring manager **screens** the application in Onboarding (first approval = screening only). The person then appears in People waiting for HR. **Payroll/HR gives the final approval from the People page.**
4. **People is a directory** (like Azure AD). There is **no separate HR page**. The People page is dynamic: each section (compensation, payroll, documents, …) shows only if the user's RBAC permission allows it.
5. **Employee ID** is given **once, at the final approval, for every role** (Combined: Onboarding approval; Segmented: HR approval on People). Never reused or changed on rehire. Temporary-access people (People MASTER §3A) never get one.
6. Final approval is required to be hired, but it does not by itself make a person dispatchable, paid or logged in; each module keeps its own checks. A Segmented person who is only screened is **not** hired.
7. **Application type = role form.** When generating the invite link, the admin picks the application type (role). The applicant fills only what that role needs (a dispatcher is not asked for CVOR, abstract and other driver documents), and the review page shows only what the applicant was asked to fill. Today only `DRIVER` is built; the other role forms come later.
8. **Temporary compensation-storage exception (owner 2026-11-18):** until the compensation storage described in [Payroll MASTER §3A](../payroll_settlements/MASTER.md) is available, an absent saved compensation record must not block final hiring approval. This does not change who determines compensation or authorize Payroll to choose different terms. Current code still blocks approval; see §4.
9. **Hiring compensation and immutable history:** The final approver determines the compensation method and rate using the available compensation fields, without role-based defaults (Combined: hiring admin in Onboarding; Segmented: HR in People). At **final** approval, the application and its approved compensation snapshot become locked historical evidence. Later authorized HR/Payroll compensation changes use effective-dated People-linked records and never alter the original application. Payroll, when operational, consumes the approved terms to calculate payment; it does not choose the terms independently. The single compensation model is defined only in [Payroll MASTER §3A](../payroll_settlements/MASTER.md).
10. **Owner-operator fuel discount at hiring (owner decision 2026-11-18):** For an applicant classified as an owner-operator, the hiring administrator must be able to select how that Person's fuel charge is priced using the **four options defined only in [Fuel MASTER §3.C](../fuel/MASTER.md)**. The option is chosen during hiring in Onboarding (Combined mode); HR confirms/selects it from People at final approval in Segmented mode and can change it later with effective dates. This is separate from compensation method and rate. After final approval, the application is locked historical evidence, not edited by later changes. **Code gap:** the four-option selector is not available in Onboarding today; no implementation authorized.
11. **Owner-operator truck versus hired driver (owner decision 2026-11-18):** Onboarding/HR establishes who is hired as an owner-operator and who is hired as a driver. A hired driver may operate a truck belonging to another owner-operator without becoming that truck's owner. The driver's approved compensation remains their own; the **owner-operator truck's operating expenses and the hired driver's pay cost are deducted from the owner's settlement**. Truck ownership/Fleet classification and assignments are effective-dated and must not rewrite history. **Company, leased and rental** trucks have company-paid operating expenses regardless of legal title; separate lease/rental provider payments do not alter the hired Person's approved compensation. The future owner-operator portal/payment flow is defined in [Payroll MASTER §2](../payroll_settlements/MASTER.md); no new Onboarding screen, code or payment flow is authorized by this rule.

---

## 2. Built flow (code today)

Routes: `app/routers/application_onboarding.py` (`/api/v1/application-onboarding`) and `app/routers/application_onboarding_admin.py` (`/api/v1/admin/onboarding`). Every admin route needs tenant admin (`require_tenant_admin`).

1. **Invite:** admin checks the email (`invite-check`) and creates a link (`invite-link`, valid 60 days, only the hash is stored). `resend-link` issues a new one; links are revoked at approval.
2. **Applicant:** fills the form (`applicant/application`, `intake`, `reset`) and uploads documents (`document-upload`); a licence goes through the DL Parser. Status `DRAFT`.
3. **Submit** → `SUBMITTED`.
4. **Review:** admin opens the application (`mark-admin-review-engaged`), corrects fields (`review-fields`, every change audited in `intake_review_audit`), accepts documents (`documents/accept`), uploads on the applicant's behalf, requests missing documents (`request-documents`).
5. **Combined only:** admin creates the person early (`materialize-person-for-combined-setup`) and saves classification and compensation before approval; code today blocks approval until both are saved (`compensation-setup`, `combined-approve-readiness`) — conflicts with owner rule §1.8, see §4.
6. **Approve** (§3) or **reject** (`reject`, `reject-again`).
7. **complete-onboarding:** a separate admin click sets `setup_status = complete`.

- `status`: `DRAFT → SUBMITTED → APPROVED | REJECTED`.
- `setup_status`: `pending → pending_downstream` at approval (both modes) → `complete` at `complete-onboarding`. `current_workflow_lane` is a queue hint only.
- Mode setting: `person_setup_ui_mode` (platform DB), `combined` (default) or `segmented`.

---

## 3. Approval transaction (Onboarding → People)

One transaction, all or nothing:

1. Find or create the Person (identity links or admin action — **not** by email alone).
2. Add / reactivate the `person_roles` row for `requested_role_code`.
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

1. **Combined is not final at approval:** `setup_status_after_approval` sets `pending_downstream` in both modes, and an extra `complete-onboarding` click is needed.
2. **Segmented has no HR final approval on People.** Today the first approval does everything. When built, it saves the logged-in user and the time, like the Onboarding approval (`approved_by_user_id`, `approved_at`).
3. **Employee ID:** `assign_employee_number_on_first_approve` (`app/services/people_workspace.py`) mints at the **first** approval in both modes, and only for one role type (`DRIVER` with `company_driver` / `owner_operator`).
4. **Screened-only people get operational access:** e.g. dispatch eligibility accepts any `APPROVED` application (People MASTER §4).
5. **Only one role works end to end:** the 7 other application types are shown disabled and refused by the backend; compensation can be saved only for a person classified as company driver or owner-operator.
6. **People page is not permission-driven:** it shows every section, compensation included, to anyone who can open it.
7. **Approval blocked by compensation:** Combined approval requires saved compensation, which cannot be saved until the Payroll tables exist (owner rule §1.8).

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
