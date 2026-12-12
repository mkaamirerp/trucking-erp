# People / Directory — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** People identity/directory is the canonical Person identity. People, Onboarding and HR are one domain (§1A); employment, compensation and deductions live once, in that domain, never in two copies. Authentication credentials remain under tenant_users. Current implementation duplicates fields in people/person_work_details; see DB-01/03, AGY P1-01/02/03. Do not drop fields until all API readers/writers and hire/dispatch/Fuel consumers are mapped. Verify tenant-scoped identity, role assignments, contact data, private fields, audit, and immutable hire packet references.



**Status:** DRAFT for owner review (2026-11-16). Merged from `PEOPLE_SOT_MASTER_PLAN.md`, `DIRECTORY_TARGET_SCHEMA_2026-11-06.md`, `PHYSICAL_DEDUPE_PHASE.md`, `PEOPLE_ONBOARDING_CURRENT_BEHAVIOR.md`, `PEOPLE_SLICE_NEXT.md` (all in git history). No new rules were added in the merge; "Code today" lines were checked against `people-slice-1`.

**Login / identity:** [`../auth/MASTER.md`](../auth/MASTER.md) — this file does not define logins.
**Open work:** root [`TODO.md`](../../TODO.md) only.

---

## 1. The rule

Everyone in the company is a **Person** (`people`). Driver, dispatcher, mechanic, HR, etc. are **roles** (`person_roles`), never a separate table or directory. **No table besides `people` stores a person's name, phone or address.** App permissions (RBAC) are not roles. Use this wording everywhere (UI copy, specs, runbooks): *Everyone in the company directory is a Person; driver, dispatcher, mechanic, HR and the other roles are what they do, not separate kinds of people.*


## 1A. HR decisions (owner, 2026-12-02 — answers to the GR-6 plan)

Source: `docs/owner_instructions/2026-12-02-gr6-plan-owner-answers.md`; plan: `docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md`. Target design, **not built**.

1. **One domain.** People, Onboarding and HR are one HR domain. RBAC splits who can do what (e.g. onboarding clerk, HR, IT access-only). The submitted application and hire packet stay frozen; onboarding screens only collect terms, and approval saves them once, in HR.
2. **Three driver types (owner 2026-12-02; replaces "two employment kinds" of 2026-11-21 for drivers):** the role stays **DRIVER**; the **applicant picks the type on the application form**, the form asks only what that type needs, and HR / the hiring admin sees the pick at review and **can change it**. **Owner correction 2026-12-06 ([owner instruction](../owner_instructions/2026-12-06-owner-operator-application-invite.md)):** for new invitations, Driver covers Company Driver or Driver Inc.; Owner-Operator uses a distinct OO application track in the same engine. The three employment relationships and their pay rules remain unchanged. Historical applications retain their original track and terms. Non-driving owner role handling and cross-track corrections remain open. (1) **Company driver** — company employee, T4, CPP/EI/income tax deducted, employee pay rules (Payroll MASTER §3E). (2) **Driver incorporated / LLC** — no own truck; drives the company's truck; paid **per mile to his corporation**, no deductions, company pays everything; needs corporation legal name, business number, HST number if registered (HST separate from pay); **T4A box 048** at year end. (3) **Owner-operator incorporated** — own truck (owned or leased in his name) and his corporation; owner-operator pay methods and deduction list (Payroll MASTER §3A–§3B); T4A at year end. **Not offered:** Staffing; a separate Contractor kind for drivers (type 2 replaces it); sole-proprietor (not incorporated) owner-operators — not accepted for now. **ID and payday for type 2 (owner 2026-12-05):** O-series ID and the owner-operator payday rule. **Worker type for type 2 (owner 2026-12-05):** `DRIVER_INC`. **Approved intake (owner 2026-12-06, [owner instruction](../owner_instructions/2026-12-06-oo-application-company-equipment-fields.md)):** Driver Inc. and OO reuse company legal name (required), BN and HST (optional); OO alone adds minimal truck/trailer information and optional equipment documents per [Onboarding MASTER §1.7A](../application_onboarding/MASTER.md). No new Person or Fleet asset created by intake. Other detailed fields and non-driving owner role handling remain open. Non-driver roles: **Company (employee)** and **Owner-Operator** as before; Contractor for non-drivers is a future item (no kind, no ID now).
3. **One effective-dated Employment record** (option a): kind, hire/start date, termination date, own truck/trailer. Every change is a new dated period; old periods are kept. Removes the `people` / `person_work_details` duplicates. Driving-only details (long-haul/city, team driver) stay on a driver-role record.
4. **IDs by series with prefix:** **E** = employee (owner is **E300**), **O** = owner-operator. **One running counter for all series** (owner 2026-12-05): the letter says the series, the number comes from the single counter. Switching kind ends the period and starts a new one with a new ID (same Person).
5. **Payee:** one payee per Person with **Pay to: Individual or Business** (business name, GST/HST number, bank). Company employees are always Individual.
6. **Company owner:** Director, an employee, E300 at signup; pay empty until he sets salary in HR.
7. **Fuel follows the truck:** card → truck → truck owner (Assets, dated ownership) → that owner-operator's payee, whoever drives. Fuel module handles **only the company's own cards**; owner-operators' own cards are not stored.
8. **Tolls follow the truck:** the toll company bills us; match by **tag or plate** (both attached to a truck number) → truck → owner. If the owner-operator's agreement says he pays tolls, deduct from his payee; otherwise company cost.
9. **Names (approved):** payee type `INDIVIDUAL`/`BUSINESS`; worker type `EMPLOYEE`, `DRIVER_INC` (screen label "Driver Inc.", owner 2026-12-05), `OWNER_OPERATOR` (`CONTRACTOR_COMPANY_DRIVER`, `THIRD_PARTY_CARRIER` removed); kind `company_driver` → `employee`; `DRIVER_DEDUCTION` → `PERSON_DEDUCTION`; `NOT_APPLICABLE_COMPANY_DRIVER` → `NOT_APPLICABLE_EMPLOYEE`; `MISSING_DRIVER_PAYEE` → `MISSING_PAYEE`; `driver_truck_only`/`driver_truck_and_trailer` → `own_truck_only`/`own_truck_and_trailer`; truck owner must be an active **owner-operator** (not driver role); no default role on applications; approve-readiness for **every** hire; `MANUAL_DRIVER` → `MANUAL_ENTRY`. Kept: licence, HOS, team driver, trip assignment, driver's usual truck, storage folder `driver_docs` (later).
10. **Migrations:** new revisions on the clean tenant baseline, squashed into one baseline before production.
11. **Order of work:** (1) good base: fix all AGY findings and GR-6 driver names; (2) tables (Employment, payees, compensation); (3) Payroll last, only after the bugs are gone.


## 1B. What HR does and does not do (owner 2026-12-02, agreed in principle; final review pending)

HR = the People & HR domain (§1A). ✅ = HR job. ❌ = not HR (owner of the action named). Basis for the HR role in Roles & Permissions.

| # | Action | HR | If not HR |
|---|---|---|---|
| 1 | Send application link | ✅ | |
| 2 | Review application | ✅ | |
| 3 | Approve / reject hire | ✅ | |
| 4 | Assign job role (Driver, Dispatcher…) | ✅ | |
| 5 | Employment kind, E/O ID, hire date | ✅ | |
| 6 | Compensation and deductions | ✅ | |
| 7 | Payee (Pay to, bank, GST/HST) | ✅ | |
| 8 | Tax forms (TD1) | ✅ | |
| 9 | Signed agreement PDF | ✅ | |
| 10 | Edit person details (address, phone, emergency contact) | ✅ | |
| 11 | Change pay terms (new dated version) | ✅ | |
| 12 | Switch kind (Company → Owner-Operator) | ✅ | |
| 13 | Documents/compliance: licences, medicals, expiry alerts | ✅ | |
| 14 | Time off / leave | ✅ (later) | |
| 15 | Notes, warnings, reviews | ✅ (later) | |
| 16 | Terminate, reason, rehire eligible | ✅ | |
| 17 | Offboarding checklist (fuel card, keys, equipment back) | ✅ | |
| 18 | Start final pay and ROE | ✅ starts | Payroll pays |
| 19 | Create login account | ❌ | IT / Access admin |
| 20 | Reset password | ❌ | IT / Access admin |
| 21 | Unlock account | ❌ | IT / Access admin |
| 22 | Change permissions | ❌ | IT / Access admin |
| 23 | Block / disable access | ❌ | IT / Access admin |
| 24 | Assign trips and loads | ❌ | Dispatch |
| 25 | Assign fuel cards and trucks | ❌ | Fuel (cards); Dispatch (truck allocation through equipment authority) |
| 26 | Calculate and pay | ❌ | Payroll |

**Owner correction 2026-12-06 ([owner correction](../owner_instructions/2026-12-06-dispatch-dedicated-equipment-after-hire.md)):** HR owns application approval, signed agreement and final hire, not the allocation of a truck number. Dispatch assigns dedicated equipment after signed agreement and final hire, independently of Load/Trip; see [Load/Trip MASTER §10](../load_trip/MASTER.md). People may display authorized equipment facts from the existing equipment authority, not write a duplicate assignment. Truck ownership is distinct from the operating Person. The signature workflow remains a separate implementation gap; this rule is not a claim that signature capture is live.

Link between them: HR terminate → system tells IT to block access (alert/task); HR approve → IT creates the login. HR never does the access action itself.

Industry items agreed for HR from the start: tax setup, documents/compliance with expiry, offboarding. Later: time off, notes/reviews, self-service portal.

---

### Post-hire pay changes: a routine raise (owner 2026-12-12, [instruction](../owner_instructions/2026-12-12-post-hire-raise-simple.md); built, Demo-tested)

- After hiring, pay is changed only in the Person's People compensation profile (`PATCH /people/{id}/compensation-setup`, tenant admin as today). The onboarding application and the signed hiring agreement are permanent records and are never changed.
- A routine raise needs **no new agreement, no signature and no approval stage**. The admin enters the new rate and picks the **effective date**.
- The change is a new effective-dated `compensation_profiles` version: the previous version is closed the day before and keeps its rate; versions never overlap; past dates are refused. Payroll uses the version that covers the work date (`pay_calc.agreement_for_work_dates`).
- **A version that a signed agreement was applied to (`compensation_agreements.applied_profile_id`) or that a pay statement was calculated from is never edited in place**, not even on its own start date: the change is refused with "choose a later effective date". A version that nothing uses, starting the same day, may still be corrected in place.
- When the rate itself changes, the person gets an email: previous rate, new rate, effective date ("Your new rate will automatically apply to eligible work performed from the effective date."). A failed or impossible email (no address) never undoes the change; the outcome is one audit row, `compensation_change_notice`. The admin who made the change is in the existing People audit row (`people_compensation_patch`).
- **A raise must start on the first day of a pay period** (owner 2026-12-12), because Payroll refuses to draft one statement whose work falls under two versions. Weekly and bi-weekly periods are Monday-to-Sunday weeks counted from the Monday of the start date; monthly periods are calendar months; semi-monthly has no defined periods, so it is not checked. A date inside a period is refused (409) and the message lists the next three period starts. The check applies when the schedule is known.
- The new version's `agreed_terms` carries the new rate keys (`method`, rate, currency, frequency; per-mile-only keys dropped when the method changes); the schedule, deductions and escrow keys Payroll reads are kept as agreed. The version it replaces is never touched.
- Effective dates ("not in the past", "today") are the company's date (its timezone), not UTC.

## 2. Tables (target and current state)

| Table | Holds | Code today |
|---|---|---|
| `people` | Every single-value fact about a person | Exists |
| `person_roles` | What job(s) the person does | Exists |
| `person_credentials` | Licences and certificates (any role); `CDL_TEMPORARY` verified rows | Exists (built 2026-11-10). Driving authorization is derived (`driving_authorization`), People Compliance tab shows it with correction vs replace flows (built 2026-12-07, awaiting owner visual acceptance) |
| `people_documents`, `people_document_files` | Files linked to `person_id` (renamed from `driver_documents`) | Exists |
| `people_hire_packets` | Immutable copy of the application at approval | Exists |
| `person_applications` | Onboarding workflow only (JSON) | Exists |
| `drivers` | **Legacy — to be dropped** | Still exist (see §8). `driver_profiles` was dropped 2026-11-18 (rename sheet row 4; licence lives on `person_credentials`) |

### `people`

- One row per human per company. **Never hard-deleted.** `status` = `ACTIVE` / `SUSPENDED` / `DISABLED` only (no `APPLICANT`).
- Name (incl. middle), date of birth, sex and height (optional; kept — owner 2026-11-16), nationality, email, address, emergency contact.
- **Email** unique per company when not empty (`uq_people_tenant_email_norm`, on `lower(btrim(email))`). People are **never merged automatically by email**.
- **Phones:** `mobile_phone`, `home_phone`, `work_phone`, stored E.164 (phone rule in `TODO.md`). Replace legacy `people.phone` and `driver_phones`.
- **Postal:** `postal_code` absorbs `zip_code`.
- **Tax ID:** `tax_id_encrypted` (SSN or SIN, one column, dedicated key, never returned in full), `tax_id_last4`, `tax_id_type` (`SSN`/`SIN`), `tax_id_country`.
- **Work single-values** (owner decision 2026-11-16: these live on `people`, not a separate record): `employment_relationship_type`, `driver_operating_subtype`, `provides_own_truck`, `provides_own_trailer`, `equipment_contribution_type`, `insurance_commercial_approved`, `is_team_driver`, `team_role_type`, experience fields.
- **Employment relationship is not an occupational role.** For the **current Onboarding compensation package (owner correction 2026-11-21)** the final hiring approver selects **Company** or **Owner-Operator** only, independent of the person's job role; **for drivers this is replaced by the three driver types in §1A item 2 (owner 2026-12-02)**. Stored values: `employee` / `driver_inc` / `owner_operator`. **Staffing and Contractor are not options** (drivers: see the three types in §1A item 2). Other People flows (e.g. the frozen temporary-access invite in §3A) have distinct rules and are not expanded by this compensation decision. **Kind of driving** (long-haul, city/local, shunt/yard) remains `driver_operating_subtype` only for the DRIVER role. Final approval writes the agreed relationship; the application snapshot remains locked.
- **Hire / termination:** today stored on `people` (current period only). **Target (owner 2026-12-02, §1A):** moves to the effective-dated Employment record; every period is kept.
- From approval: `employment_history`, `personal_references` (JSON), `agree_*` consents.
- **Every edit** writes `tenant_audit_logs` in the same transaction (old → new, who, when).
- **Not on `people`:** roles, credentials, logins, workspace admin authority.

### `person_roles`

- Allowed codes (9; owner decisions 2026-11-16 and 2026-11-21): `DRIVER`, `DISPATCHER`, `HR`, `MECHANIC`, `PAYROLL`, `SAFETY`, `OFFICE_ADMIN`, `OTHER`, **`DIRECTOR`**. The original eight match the original application types; `DIRECTOR` is a job role only, not an application type. Owner-Operator is now approved as an application type only (Onboarding MASTER §1.7), never an additional occupational role. Keep the nine existing occupational role codes unchanged; separate the currently coupled code sets before introducing the OO track. New occupational role codes need owner approval.
- **Company owner at signup (owner 2026-11-21, supersedes the 2026-11-05 "creator gets no occupational role" rule):** the owner is also an employee. Provisioning gives the owner the job role **`DIRECTOR`** by default (changeable later in People), **Owner access** (full) in RBAC, and an **Employee ID** (the company's first, 300) so the owner can be paid like any employee. Dividends are outside payroll.
- Unique per person + role. **Rehire reactivates the same row**; never a second row.
- `OWNER` is **not** a role. `OWNER_OPERATOR` is not a role — it is `employment_relationship_type` on `people`. Workspace admin strings (`TENANT_*`, `ADMIN`) are never roles; code rejects them (`FORBIDDEN_OCCUPATIONAL_ROLE_CODES`).
- App permissions are RBAC, not `person_roles`.

### `person_credentials`

- `credential_type`: `CDL`, `DOT_MEDICAL_CARD`, `MECHANIC_CERT`, `FORKLIFT`, `TDG`, `OTHER`; number, class, region, country, endorsements, restrictions, conditions, issue/expiry, `is_current`.
- No duplicate on (type, number, region, country) trimmed + uppercased.
- **One current CDL per person.** Other types may have several current rows.
- Renewal = new row, old row `is_current = false`.
- Replaces `driver_profiles` and the licence columns once on `drivers` and `people`.

### `people_documents`

- Linked to `person_id`; optional `credential_id` when the file proves a credential.
- For a credential proof, the **credential's** expiry is authoritative; document `expiry_date` is for non-credential docs (insurance, contracts).

### `person_applications`

- Workflow only. Form data lives in `intake_payload` / `intake_submitted_snapshot` (JSON); admin corrections in `intake_review_audit`. Tax ID only in the encrypted columns, never JSON.
- Keeps `application_type` (which form) and `requested_role_code` (role granted at the final approval; it must be assigned or the application cannot be approved).
- Statuses and lifecycle: Onboarding MASTER.

---

## 3. Approval (onboarding → People)

Approval rules, the approval transaction, the field map, Combined/Segmented modes and Employee ID: [`../application_onboarding/MASTER.md`](../application_onboarding/MASTER.md). **Hard rule (owner 2026-11-20):** no one is in People until the application is finished; the final approval creates the Person as ACTIVE with an assigned role (Onboarding MASTER §1.0). In Segmented mode the screened application waits on the People page under the **New hire** menu (an application list, not in All users) and HR's final approval there (`hr-approve`) creates the Person; People sections are shown by RBAC permission.

**Compensation after hiring:** People provides the staff interface for reviewing a person's **current approved compensation**. Authorized changes, including after a role change, go through the People & HR approval workflow. Changes are effective-dated and audited; HR picks the effective date, never earlier than the day after the last pay run ([Payroll MASTER §3A](../payroll_settlements/MASTER.md), owner 2026-12-02). The original Onboarding application and its approved compensation snapshot stay locked. In the target design, Payroll uses the effective terms and applicable company policies during settlement. The **single compensation model and its current Company/Owner-Operator pay-method choices** are defined in [Payroll MASTER §3A](../payroll_settlements/MASTER.md), not duplicated here. Actual toll and IFTA deductions, settlement shortfalls and carry-forward are Payroll work, not People/Onboarding compensation calculations.

**Driver versus owner-operator truck cost (owner decision 2026-11-18):** A hired Person with the DRIVER role can operate a truck owned by a **different** Person classified as an owner-operator. Keep the operating driver's identity, employment relationship, compensation and audit history separate from the truck owner's identity and settlement. Payroll allocates eligible owner-borne expenses and the hired driver's pay cost to the owner-operator's settlement, while preserving the driver's approved compensation. See [Tolls MASTER §2](../tolls/MASTER.md) for the approved toll payer agreement. Effective-dated truck ownership and driver assignments preserve prior facts. Future owner-operator portal and payment to their driver are documented in [Payroll MASTER §2](../payroll_settlements/MASTER.md), **not built**. People does not post fuel/toll deductions. **Company, leased and rental** Fleet trucks have company-paid operating expenses regardless of registered owner or operating driver's employment relationship; lease/rental provider payments are separate company obligations, not a Person's compensation (see [Payroll MASTER](../payroll_settlements/MASTER.md)).

**Owner-operator fuel discount selection (owner decision 2026-11-18):** Authorized HR in People can view and edit the Person's approved O/O fuel discount option, including later in service. This is a **fuel-charge pricing policy**, not the person's compensation method/rate; the four available modes are defined only in [Fuel MASTER §3.C](../fuel/MASTER.md). Changes preserve effective-dated history and never change the locked Onboarding application. **Code gap:** no O/O discount selector in the People UI today; no implementation is authorized by this note.

---

## 3A. "+ Add person" = temporary-access invite (owner 2026-11-16, not built — **FROZEN**)

**Frozen (owner 2026-11-16) until RBAC can give a "Read and write" permission that is not company admin.** Today the only full level maps to `TENANT_ADMIN` and Casbin runs in shadow/pilot only. Do not build any part of this until the owner unfreezes it.

**Approved mockup:** [`./Add_Person_Invite_Mockup.html`](./Add_Person_Invite_Mockup.html) — build to it, nothing added.

- For someone who needs time-limited access without being hired: e.g. a contract auditor, someone checking payroll, a temporary dispatcher.
- **The button is only for temporary access** (no extra checkbox to turn the invite on).
- **Admin box:** email, **role** (the 8 roles), **access: Read and write or Read only**, "works for us as" **Contractor** (fixed: not an employee, no Employee ID; a contractor can be anyone, e.g. a part-time mechanic or an auditor), **access end date**, and a **"No HR approval required"** checkbox. The audit log records who sent the link (the logged-in user), when, and to whom.
- **Sign-in:** with "No HR approval required" ticked, the person can sign in as soon as the form is submitted; otherwise only after HR or an admin approves them on People.
- **Form the person sees:** first name, last name, company name (e.g. their audit company), phone, address, password and confirm password. Nothing else.
- **One-time link:** it has an expiry; once the form is submitted the link expires and is **deleted** (no leftover tokens or files).
- **Approval** (when required): same as hiring — the person shows in People, and HR or an admin opens them there, approves **compensation terms**, if applicable; payment calculation belongs to future Payroll (see Payroll MASTER §3A), and this does not reopen an Onboarding application.
- **No Employee ID** for temporary access.
- **End of access:** the admin sets the end date; access is removed automatically on that date.
- What they can see is set by RBAC permissions. Hiring still goes through Onboarding only.
- Code today: the button is disabled; the accept side exists (`tenant_user_invites`, `POST /api/v1/auth/accept-invite`); the send side was removed (TODO 3b); there is no access end date (only the link expires).

---

## 4. Dispatch eligibility (current code)

A new Trip assignment needs: the Person **ACTIVE**, an active `DRIVER` role (granted only by the final hiring approval) and no `termination_date` on or before today (`app/services/trips.py`, `person_assignment_block_reason`). Pay readiness is **not** part of eligibility. Existing assignments are kept.

---

## 5. Removing the legacy driver tables

End state: `drivers` is dropped. Already done 2026-11-18: `driver_profiles` dropped (`pp04`), `driver_person_extensions` renamed `person_work_details` (`pp03`, owner decision A: it stays as the person-keyed work-details table), `driver_phones` replaced by `person_phones` (`pp02`, owner decision B).

| Dropped | Moves to |
|---|---|
| `drivers` | hire/term → `people`; "is a driver" → `person_roles.DRIVER` |
| `driver_profiles` | `person_credentials` (DONE 2026-11-18) |
| `driver_person_extensions` | renamed `person_work_details` (DONE 2026-11-18, kept as a person-keyed table) |
| `driver_phones` | `person_phones` (DONE 2026-11-18) |

Before `drivers` can go, these re-point from `driver_id` to `person_id` (composite FK, delete blocked; **fail-closed** — migration stops and lists rows it cannot resolve): `loads`, `trips`, `future_movement_plans`, `driver_equipment_defaults`, `equipment_current_attachments`, `fuel_transactions`, `fuel_card_account_assignments`.

Non-operational Payroll scaffolding (`pay_profiles`, `pay_entries`, `pay_run_items`) still uses `driver_id`; its migration stays at a separately approved Payroll checkpoint. The **target** compensation/payee ownership is already decided: tenant-scoped `person_id` (Payroll MASTER §3A). This does not authorize any schema or Payroll code change now.

Order: one table per change, inventory writers → readers → stop writes → migration → screen proof. Do not reorder without owner approval.

---

## 6. Done so far

- Read rewire (Checkpoints 1–3): People, onboarding admin, dispatch picker read from `people` + roles.
- `drivers` contact columns dropped; `drivers` licence columns dropped.
- `people` directory columns added; licence columns removed from `people` again after `person_credentials` was built.
- `person_applications` contact columns dropped (JSON is the source).
- `driver_documents` → `people_documents`.
- `people` email unique index.
- `tenant_users` first/last name dropped; login reads the name from `people` (Identity step 3).

---

## 7. Not decided

- Engagements (work periods) table — deferred; hire/term on `people` until then.
- Payee-link implementation and migration — Payroll checkpoint; **target `person_id` ownership is already decided** in Payroll MASTER §3A.
- The three application status fields — kept for now.

---

## 8. Legacy code

Legacy driver code found in the reviews is listed in `TODO.md` (Identity items 8 and 8a, People code notes). Dispatch eligibility target is in §4.

- **Owner-Operator application (2026-12-07):** built per [Onboarding MASTER §1.7B](../application_onboarding/MASTER.md): type `OWNER_OPERATOR`, role `DRIVER`, relationship `owner_operator`; company name reaches the Payee (BUSINESS) at final approval; trailer supply prefills hiring `own_trailer`.

## Offer, bank and TD1 storage (2026-12-07)
No bank or TD1 storage exists today (the matrix above lists permissions, not built features). Approved business rules and the proposed permanent locations (one agreement record for hire and later compensation changes, `payee_bank_accounts`, official TD1 forms as People documents) are in Onboarding MASTER §7; none is built. Licence correction vs renewal: Onboarding MASTER §1.7E. Expired and temporary licence rule: §7.10. Seven historical CDL corrections done on Demo 2026-12-07 (see Onboarding MASTER §1.7E).
Temporary licence, derived driving authorization and People-side licence replacement are built (Onboarding MASTER §1.7E and §7.10); TD1 claim storage proposal: Onboarding MASTER §7A.2.
