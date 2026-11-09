# TruckERP — Universal People Lifecycle and Hiring Architecture Review

**Status:** OWNER PRODUCT DECISION CORRECTED — DESIGN REVIEW ONLY; IMPLEMENTATION NOT YET AUTHORIZED  
**Date:** 2026-11-09  
**Revision:** Combined/Segmented final-approval rules corrected following owner clarification. This supersedes the prior version's incorrect universal separate-Hired-button design.  
**Scope:** Onboarding, People/HR, job roles, employment relationship, compensation, Employee ID, downstream operational eligibility, login/RBAC, rehire, and legacy records. **Person-first; no occupation controls the hiring model.**

> **Governing rule: Employee ID is issued at the FINAL approval, regardless of occupational role.** In **Combined mode**, the hiring manager's **first application approval is the final hiring approval**. In **Segmented mode**, the hiring manager's first approval is **screening only**, and **HR's approval on the People screen is final hiring approval**. There is **no extra Hire button in Combined mode**. The same permanent Employee ID policy applies to every eligible workforce relationship: employee, contractor, owner-operator, and others. The Hired business fact must be recorded at whichever approval is final.

## 1. Verified source snapshots and limits

- Cursor's local `people-slice-1` checkout was reported at `d63a892cd0d6527987c48226ce2651fe695fa640`.
- The GitHub `people-slice-1` branch was verified at `5beadc66e31cbc4e5a63ced7be864d5914b8cc4e`.
- GitHub comparison confirmed **19 commits ahead, 0 behind**: `d63a892c` is an ancestor of `5beadc66`, not a conflicting independent branch. The newer changes include Employee ID, tax/PII, onboarding documents, UI, migrations, and tests.
- Once the local checkout is confirmed clean, on the intended tracking branch, and free of work needing protection, `git pull --ff-only` is a normal fast-forward approach **if separately authorized**. Do not reset, overwrite, merge, or modify the user's worktrees by inference.
- The Employee ID implementation exists in the inspected remote `5beadc66` snapshot and was not present in Cursor's reported local `d63a892c` snapshot. Do not combine claims from different commits without labeling them.
- Evidence: read-only code inspection and Cursor's supplied inspection reports. **This is not a claim of full repository/runtime validation**; no database integration tests, deployment, or local uncommitted-code review were performed.

**Source anchors:** [application approval](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/routers/driver_onboarding.py#L2878-L3009), [People model](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/models/person.py), [People services / Employee ID](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/services/people_workspace.py), [onboarding completion](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/services/person_application_onboarding.py), [Trip assignment](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/services/trips.py#L560-L624), [People UI](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/apps/web/src/pages/PeopleWorkspacePage.tsx), [compensation](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/app/services/driver_compensation_setup.py), [Employee ID migration](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/alembic_tenant/people_employee_number_ddl.py).

## 2. Locked universal People principles

1. **One Person:** Each human has one canonical `people` identity. A Person record by itself does not prove hiring, and neither a separate Driver directory nor an occupational role defines who someone is.
2. **Job roles:** DRIVER, DISPATCHER, MECHANIC, MANAGER, HR, and other jobs are occupational roles; one Person may hold several. An application's requested role is an input to review, not automatically the final HR job configuration.
3. **Employment relationship:** Employee, contractor, owner-operator, etc. describe engagement, **not** occupational roles. Internal payee classifications are separate financial-domain facts.
4. **Final approval is mode-dependent:** Combined = first/application approval; Segmented = second/HR approval. **Do not state globally that application approval never means Hired.**
5. **Hired is a durable business fact:** Record final approval as `people.hired_at`, `people.hired_by`, with mandatory audit, but **do not require a separate universal Hired button**. `people.status` (`ACTIVE` / `SUSPENDED` / `DISABLED`) is not the hiring state.
6. **Employee ID:** Permanent, tenant-unique `employee_number`, labeled **Employee ID** for every workforce category. Mint once at final approval, never for initial screening-only approval; never reuse or change on rehire. `people.id` remains the technical key.
7. **Operational eligibility:** Final hiring is a prerequisite for newly engaged workers but does not alone grant operational, regulatory, credential, equipment, payroll, or safety readiness. Each operational module applies its own checks. Preserve historical and grandfathered assignments.
8. **Login and RBAC:** Workspace account access and privileges are independent of occupation and hiring. Hiring does not automatically provision accounts or remove Tenant Root Admin authority.
9. **Evidence preservation:** Once approved, application intake and immutable approval-time packet/document history must not be rewritten by later People edits. Existing payroll history and Load/Trip records are likewise preserved.

**Constraints preserved:** Do not invent a new `person_engagements` table for this slice. Do not repurpose `people.status`. The existing `complete-onboarding` setup mechanism is not an independent *hiring decision*; it must be reconciled with the mode's final approval so operators are not asked to click another button after Combined approval. Canonical People and Load/Trip documents require an owner-approved reconciliation for changes that conflict with them.

## 3. Two-mode decision — AUTHORITATIVE

| | **Combined** (`person_setup_ui_mode=combined`) | **Segmented** (`person_setup_ui_mode=segmented`) |
| --- | --- | --- |
| Intended organization | Small fleet / one authorized operator handles setup | Larger organization / split responsibilities |
| Application review | Hiring manager reviews candidate | Hiring manager reviews candidate |
| Roles and compensation | Hiring manager configures **before application approval**, on the application screen | HR configures **after screening approval**, in People |
| First application approval | **FINAL hiring approval** | **SCREENING approval only** |
| People destination | Person lands in People **hired and onboarding complete** | Person lands in People **waiting for HR** |
| Second approval | **None. No extra Hire button or HR-approval requirement** | **HR Approve** in People, after required setup |
| Permanent Employee ID | **Assigned at application approval** | **Assigned at HR's People approval** |
| `hired_at` / `hired_by` | Recorded by application final-approval transaction | Recorded by People HR final-approval transaction |
| Login / operational access | Still governed by independent account and operational checks | Same independent checks after HR final approval |

**The shared business rule is final approval, not a fixed API endpoint.** Both modes must invoke a common, idempotent finalization operation that records Hired, mints/preserves Employee ID, writes mandatory audit, and completes the relevant onboarding lifecycle **in the same transaction**. The UI trigger is different by mode; do not create a second Combined hiring step just to reuse a People endpoint.

**Combined means all required hiring-manager-controlled setup is finished BEFORE the final application approval.** There must be no subsequent “Mark Hired” or “Mark onboarding complete” operator requirement to finish hiring. This does **not** imply automatic dispatch eligibility, financial posting, or login activation.

**Segmented means the first approval must NOT mint an Employee ID or record Hired.** After handoff to People, HR confirms the final role(s), relationship, hire date, compensation and required setup, then clicks **Approve** there. HR's approval completes hiring and issues the Employee ID.

## 4. Six owner decisions — revised to reflect the final-approval rule

| Decision | Locked answer | Engineering implications, not extra workflow steps |
| --- | --- | --- |
| **A. Store hiring** | Add `people.hired_at`, `people.hired_by`, plus a mandatory audit record; no new engagement table in this slice. | Same finalization logic is called by Combined application approve or Segmented People HR Approve. `hire_date` is the business effective date, distinct from the decision timestamp. |
| **B. Combined mode** | **ONE approval**. Hiring manager reviews, assigns roles and compensation, then clicks **Approve** on the application. It hires and issues Employee ID immediately. | **Remove the prior proposal for separate Approve/Hired buttons.** |
| **C. Segmented mode / minimum readiness** | First approval passes screening and transfers to People. HR completes **employment relationship, hire date, at least one occupational role, and appropriate compensation/setup**, then clicks **Approve** on People. | No universal driver-specific fields or driver-specific pay model. Module/jurisdiction checks remain with those owners. |
| **D. Existing People** | Grandfather existing People as hired and preserve/complete the established Employee ID numbering policy. | Never invent historic hiring dates or actors; define a minimal auditable cutover marker/recognition for consumers. New People after cutover must follow final approval. |
| **E. Label** | **Employee ID** for employees, contractors, owner-operators and all applicable relationships. | An internal `employee_number` column remains acceptable. |
| **F. Operational use** | Final hiring is **required but not sufficient** for newly hired workforce access/assignment. | Implement consumer gating in a separately reviewed slice while protecting existing records, compensation preparation and Load/Trip invariants. |

**Legacy rule:** Existing People are recognized as hired by the owner's cutover decision, but this is not permission to fabricate `hired_at` or `hired_by`. A null hiring timestamp can denote a grandfathered record **only when independently established by a cutover mechanism**; it cannot generally make new People implicitly hired.

## 5. Universal business lifecycle

### Combined: one final approval

`Invite/Draft → Submitted → Hiring manager reviews + sets final job roles, relationship, compensation → APPROVE (FINAL: Hired + Employee ID + onboarding complete) → People roster → module-specific readiness`

**No second hiring or completion button.** Repeated approval returns the already approved person without reminting the ID or overwriting frozen evidence.

### Segmented: two distinct approvals

`Invite/Draft → Submitted → Hiring manager APPROVE (screened only) → People / HR pending → HR finalizes roles, relationship, compensation and hire date → HR APPROVE (FINAL: Hired + Employee ID + onboarding complete) → module-specific readiness`

The People record and historical approved application can exist **before** the segmented HR decision. The applicant's requested role can be visible as review intent; it is not conclusive proof of the final authorized role setup.

### Other independent facts

- `person_applications.status=APPROVED`: **in Combined, this is final hiring approval**; **in Segmented, this records screening approval**. The mode and recorded final Hired fact are needed for interpretation; the same status string does not have identical hiring semantics across modes.
- `setup_status`, `onboarded_at/by`, `current_workflow_lane`: current software treats setup completion as a separate step. **Target:** Combined final approval finishes the onboarded/setup lifecycle without another operator action; Segmented remains pending until HR final approval. Do not silently conflate these statuses with payroll or operational readiness.
- `people.status=ACTIVE`: directory/lifecycle availability, not a reliable hired indicator. Account/RBAC and operational modules remain separate.
- `people_hire_packets`: immutable application-approval evidence. In Combined mode the same approval also hires; in Segmented it is screening evidence pending HR. Employee ID is authoritative on live People, not a mutable or retrospectively rewritten frozen packet.

## 6. Consumer × final-approval gate matrix

| Consumer | **Combined: application final approval** | **Segmented: first screening approval** | **Segmented: HR final approval** | Dependency / protection |
| --- | --- | --- | --- | --- |
| Application workflow | `APPROVED` + frozen evidence; hiring finalized | `APPROVED` + frozen evidence; queue `hr_payroll` | Preserve application snapshot; mark downstream completion | Do not rewrite frozen intake/docs |
| People identity | Create/link canonical Person and copy approved intake | Create/link canonical Person and copy approved intake | Update/confirm Person fields without creating a duplicate identity | Never dedupe by email alone |
| Hiring fact | **Record `hired_at/by`** | **No Hired fact** | **Record `hired_at/by`** | Mode-specific trigger, common audited finalizer |
| Employee ID | **Mint/preserve once** | **No mint** | **Mint/preserve once** | No DRIVER-only eligibility; tenant unique, atomic and idempotent |
| Occupational roles | Final configured job role(s) | Candidate/requested roles can be staged; not proof of final hire | HR confirms final role(s) | People role-editing is read-only today; Segmented needs HR ownership |
| Employment relationship | Final configured relationship | May remain pending | Final configured relationship | Employee vs contractor/O/O distinct from job role |
| Compensation | Configured in combined application before approval | Not required for screening approval | HR configures in People before HR final approval | Combined provisional row and People active-driver dependency need compatibility handling; no driver-first hiring model |
| Onboarding completion | **Complete automatically at final application approval** | **Remain pending downstream** | **Complete at HR final approval** | Existing `complete-onboarding` API is a compatibility mechanism, not an extra button |
| Operational roster/assignments | Hired condition is satisfied, but module readiness still applies | **Not hired; should not become newly assignable** | Hired condition satisfied, but readiness still applies | Current code activates Driver on first approval; enforce safely in later cross-module slice |
| Compliance/credentials | No blanket qualification granted | Evidence may be reviewed | No blanket qualification granted | Module-specific checks, no universal licence requirement |
| Workspace login and RBAC | No automatic login/access grant | No automatic grant | No automatic grant | Root Admin and role permissions are separate |
| Payroll / posted history | Setup can exist; no automatic posting | HR may prepare setup; no posting implied | No automatic posting | Keep immutable finance and historic keys |
| Legacy / rehire | Preserve existing Person and number | Do not mint another number | Preserve existing number on final decision | Grandfathered records must not be disabled inadvertently |

**Intermediate rollout caveat:** An initial implementation of the correct approval/Employee ID decisions may precede full dispatch/operational gating. During that interim, current code may still allow assignment after segmented screening approval. **This is a known transitional inconsistency, not correct final behavior.** The later eligibility slice must address it without breaking operational history.

## 7. Current code reality versus the corrected target

| Verified in GitHub `5beadc66` | Target / gap |
| --- | --- |
| Combined application can configure driver compensation before approve using a provisional inactive `drivers` record; readiness blocks selected DRIVER approvals | Preserve the ability to configure compensation **before** Combined final approval, but generalize hiring semantics across all occupational roles without imposing DRIVER fields on other jobs |
| Application approval calls `_ensure_person_entities_for_application(...activate=True)` and creates/activates occupational and relevant operational records | The code currently uses approval as operational promotion in **both** modes; Segmented screening must eventually avoid inappropriate eligibility |
| Approval sets `setup_status=pending_downstream` in **both** modes | **Misaligned for Combined:** owner wants People onboarding complete at first/final approval; keep Segmented pending until HR final approval |
| `complete-onboarding` exists and its UI button appears for Combined DRIVER setup | **Misaligned for Combined:** no separate operator completion button after final approval. Preserve underlying setup lifecycle safely; don't mistake its current API location for final hiring authority |
| People workspace has compensation edits but relies on an **active** operational Driver record | Segmented HR must be able to set appropriate compensation before HR final approval. Dependency needs a small compatibility fix rather than enabling premature dispatch |
| People roles are read-only in current UI; role mutations occur via onboarding/provisioning | Segmented HR final role configuration is missing; cannot genuinely promise HR sets roles without this capability |
| Remote Employee ID service currently mints only for certain DRIVER application relationships on application approval | **Combined:** keep approval as the mint point but make universal. **Segmented:** do **not** mint on first approval; mint on People HR final approval |
| Employee ID migration backfills all People rows | Owner accepts legacy grandfathering and numbering; preserve numbering and audit cutover recognition without synthetic historic actors/dates |
| Approval-time packet may contain `employee_number` (remote branch code) | Freeze packet on application approval. Employee ID always read authoritatively from live Person; do not rewrite past packets, or rely on packet ID as hiring fact. Reassess future packet field only as a bounded schema/presentation choice, **not a prerequisite to this correction** |
| `people.status` defaults ACTIVE, including independently invited workspace users | Never interpret ACTIVE as final approval/Hired |
| Trip assignment checks operational activity, Person ACTIVE and approved/grandfathered application, not final Hired | Segmented screening can currently make someone assignable; later gate must respect Load/Trip master and established historical behavior |
| RBAC People routes currently use admin checks and prospective People permissions are not uniformly enforced | HR Approve needs an explicit authorized actor check; occupational HR role alone is not access permission |

**Canonical references:** [People source-of-truth master](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/docs/people_driver/PEOPLE_SOT_MASTER_PLAN.md), [implemented onboarding behavior](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/docs/people_driver/PEOPLE_ONBOARDING_CURRENT_BEHAVIOR.md), and [sole Load/Trip master](https://github.com/mkaamirerp/trucking-erp/blob/5beadc66/docs/load_trip/MASTER.md). They describe some older behavior and must be reconciled by owner-approved change when code is implemented; do not silently treat this draft as an edit to those canonical files.

## 8. Bounded implementation order (proposal only)

### Slice 1 — Final-approval semantics and universal Employee ID

1. Add nullable `people.hired_at`, `people.hired_by`; implement one **transactional, idempotent and audited final-approval helper** for final hiring and Employee ID mint/preservation. Check tenant isolation and concurrent requests. **No extra Combined action.**
2. **Combined:** the existing application **Approve** remains the **only final approval**. It requires the final role(s), employment relationship, hire date and appropriate compensation/setup; it records Hired, mints Employee ID for all occupational roles, and marks onboarding complete in People **in that approval flow**. Adjust or retire the additional Combined “Mark onboarding complete” *operator step* safely.
3. **Segmented:** first application approval remains screening-only, copies/locks the approved application and routes to People/HR; it must not mint Employee ID or record Hired. Add **HR Approve** on the People page, where HR finalizes the relationship, hire date, occupational roles, compensation and other mandatory setup. That HR approval records Hired, mints Employee ID and completes onboarding.
4. Generalize Employee ID qualification to **all occupational roles and workforce relationships**; preserve legacy number sequence, existing IDs and rehire continuity. Do not create a Driver-specific hiring service or a separate identity.
5. Preserve Combined provisional compensation setup, Segmented pre-final-approval compensation capability, the immutable approval packet/documents, account/RBAC independence, and old history. Treat packet ID as historical snapshot data; display the **live People Employee ID** as authoritative.
6. Grandfather existing People as Hired according to the owner decision, without fabricating historical decision actors/timestamps; ensure a safe cutover recognition. The exact representation is a bounded migration proposal for owner review.
7. If changes to operational activation are deferred, clearly report that Segmented candidates may remain eligible in the interim. Do not misreport Slice 1 as end-to-end hiring gate enforcement.

**Slice 1 product acceptance:** Combined requires **one** application approval and assigns Employee ID there; Segmented requires **two** approvals and assigns Employee ID only at the second (HR People) approval. Both reach People **complete** upon their final approval. No duplicate Person and no second ID.

### Slice 2 — Enforce Hired in operational consumers, separately reviewed

1. Introduce Hired-required gating for **newly engaged** workers in the appropriate module interfaces; preserve each module's role, licence/compliance, equipment and safety gates.
2. Preserve grandfathered records, active/in-progress/historical Trip assignments, legacy/unlinked operational keys where documented, custody events, payroll history and financial immutability.
3. Address the **Segmented screening versus operational activation** coupling without breaking HR compensation preparation. Do not casually delete provisional operational records or assume every worker is a driver.
4. Update authoritative People and Load/Trip docs and cross-module tests before changing shared behavior. Keep broader financial/RBAC refactors out of the initial approval slice.

**Slice 2 acceptance:** A newly screening-approved but not HR-final-approved candidate is not newly operationally eligible; final approval is necessary but not enough; historical work and legacy workers remain safe.

## 9. Focused validation and tests

**Before edits:** Confirm exact local branch, tracking ref, `git status`, recent commits and any uncommitted changes; fast-forward only when authorized. Pin tests and file claims to the **same** commit.

**Slice 1 must test:**

- **Combined:** one button/one final approval; after correct universal setup, People shows Hired and complete, Employee ID minted once; no extra Hire/Mark Complete action; repeated/concurrent approval idempotent.
- **Segmented:** first manager approval transfers application and evidence, leaves HR pending, **no Employee ID/no Hired**; HR can edit final roles, relationship, hire date and compensation; **HR Approve** then records Hired, onboarding complete, and Employee ID once.
- Mixed occupational roles (not only DRIVER), employee, contractor and owner-operator relationships; manual People/workspace-user edge cases; rehire keeps ID; previously numbered People are grandfathered without invented historical actor/date.
- Audit failure rolls back final approval and Employee ID together; no cross-tenant leakage or duplicate numbers; approval-time packet immutable; no automatic RBAC/account grants.
- Combined provisional compensation and Segmented pre-hire HR compensation still function; no accidental payroll posting; migrations use disposable tenant DBs.

**Slice 2 must test:** Newly screened-only Segmented person is not assignable; final-approved but operationally unqualified worker still blocked; qualified hired worker assignable under module rules; grandfathered workers and same-driver existing Trip assignment exceptions preserved; no loss of custody or historical pay; both setup modes preserved.

**Engineering details needing targeted review, not renewed product debate:** `hired_by` actor key; finalizer and audit transaction boundary; new HR Approve RBAC capability; safe legacy-cutover representation; source-of-truth for mandatory HR/role configuration by occupation; existing payee/compensation preparation; exact consumers requiring enforcement; migration order, tests and rollback.

## 10. Authorization boundary

- **This document corrects the previously wrong Combined-mode design.** There is **no universal second Hired button**. **Final approval** is the hiring event: application approval in Combined, People HR approval in Segmented.
- The owner has accepted the **product direction and corrected mode rules** and has separately authorized **committing this documentation to Git**. No application code edits, database migration, merge, or deployment are authorized.
- Before implementation, a concise file/contract impact and rollback proposal must be reviewed, especially where the existing People and Load/Trip masters differ from these final-approval rules. Do not create a competing Load/Trip master.