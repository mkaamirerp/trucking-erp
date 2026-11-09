# People Directory UI overhaul (mockup → TSX)

**Status:** Approved for direction; owner corrections 2026-11-09. **STOP before implementation** until execution is authorized separately.

**Overview:** Frontend-only replacement of People workspace UI at `/operations/people/*` with the unified Directory mockup (nested shell under TopNav). Wire existing APIs; no schema/API/operational-rule changes. Legacy detail remains until parity is verified.

**Design reference:** `C:\ERP\People\TruckERP_Unified_Directory_Mockup.html` (layout/tokens; external to repo).

## Scope lock (approved)

| In scope | Out of scope |
|----------|----------------|
| `apps/web/` People module UI: layout, styling, routing shell, reorganization of **existing** React panels and API calls | Shared models, API contracts, database schema, migrations |
| Copy mockup **visual** structure from HTML mockup | New tables, new People endpoints, hiring-mode backend changes |
| Empty states / honest copy where mock data has no backend | Falsely implementing Combined/Segmented hiring rules not yet in API |
| Implementation stages (shell → list → stubs → person → tabs → parity) | Deploy or migrations without **separate** owner approval |

---

## Owner corrections (2026-11-09)

1. **New Hires is universal** — Directory rail label and UX are occupation-independent. `DriverOnboardingAdminListPage` may be used only as a **temporary** application-workflow bridge inside Directory chrome. Do **not** frame New Hires as “driver onboarding” or imply non-DRIVER application types are fully supported if they are not today.
2. **Terminated ≠ DISABLED** — **Employment termination** (`termination_date`, ended employment context) is separate from **People lifecycle** (`ACTIVE` / `SUSPENDED` / `DISABLED`). The Terminated view must not equate “every disabled person” with terminated. DISABLED people belong in directory filters / lifecycle UX, not silently folded into Terminated.
3. **Occupational roles ≠ RBAC** — **`person_roles`** (job function: DRIVER, DISPATCHER, …) are People domain. **`AdminRolesPage`** is **workspace authorization** (software access). UI copy, tabs, and links must never merge “access policy” mock matrix with job role chips.
4. **People is universal** — Profile foundation = identity, contact, employment, lifecycle. Driver-specific panels appear **only when** relevant roles/data exist — not as the default Directory shape.
5. **Hiring architecture (display-only honesty)** — **Combined:** application approval = final hiring decision + Employee ID event (when backend does so). **Segmented:** manager approval = screening; HR final approval in People issues Employee ID. Do **not** add a second “Hire” button in Combined mode in this UI work. Backend for these rules is **separately scoped**; this overhaul must **not** claim Combined/Segmented behavior is implemented beyond what current APIs already expose.
6. **Parity before cutover** — Preserve every existing People feature: core fields, documents, immutable hire packets, maintenance audit, compensation setup, driver profile / role-attached config, operational driver visibility, suspend/disable/reactivate, account security, all current deep links. **Do not retire** the legacy `PersonDetailView` layout until a written parity checklist passes in browser.

---

## Where it lives

| Surface | Decision |
|---------|----------|
| **URL** | Keep `/operations/people/*` (no route rename). |
| **App shell** | **Nested:** global `Layout` + TopNav unchanged; mockup **Directory rail + sticky top bar + content** inside People only. |
| **Entry file** | `apps/web/src/pages/PeopleWorkspacePage.tsx` → thin router; new `apps/web/src/pages/people-directory/`. |

---

## Routing (match mockup destinations)

| Mock rail | React route | Data / behavior |
|-----------|-------------|-----------------|
| Overview | `/operations/people` (default) | `listPeopleForWorkspace`; tiles; **no** fake hiring-mode actions |
| All people | `/operations/people/directory` | List API + client filters |
| New hires | `/operations/people/new-hires` | **Universal** applications / pending hire; temporary bridge to existing person application admin UI |
| Groups | `/operations/people/groups` | Empty — no groups table |
| Roles and access | `/operations/people/roles` | **Workspace authorization:** link to AdminRoles; not where `person_roles` are edited |
| Terminated | `/operations/people/terminated` | **`termination_date` set**; not `status === DISABLED` as proxy |
| Audit log | `/operations/people/audit` | Honest stub; per-person Activity uses `listPersonWorkspaceAuditLog` |
| Sign-in log | `/operations/people/sign-ins` | Honest stub unless tenant API exists |
| Person | `/operations/people/:personId` + `/:tab` | `getPersonWorkspaceDetail` + all existing panels |

---

## Styling approach

- Scoped `people-directory.css`; root class `people-directory`.
- Bebas Neue only where mockup uses it; responsive breakpoints from mockup.

---

## Component breakdown

| Component | Responsibility |
|-----------|----------------|
| `PeopleDirectoryShell.tsx` | Rail, top bar, search, `Outlet` |
| `PeopleDirectoryOverview.tsx` | Hero, tiles |
| `PeopleDirectoryList.tsx` | Mockup table; reuse current list logic |
| `PeopleDirectoryNewHires.tsx` | Universal framing + temporary application admin bridge |
| `PeopleDirectoryPersonPage.tsx` | Header, cmd toolbar, blade nav |
| `people-directory/tabs/*` | One tab module per mock section |

---

## Person profile: tabs and wiring

**Foundation (always):** identity, contact, address, emergency, employment dates, lifecycle status, occupational **`person_roles`**, notes.

**Conditional:** license, CDL/medical, driver extension, operational driver, compensation — same guards as legacy page.

| Mock tab | Wire to | Omit / honest empty |
|--------|---------|---------------------|
| Overview | Universal fields + lifecycle; application summary if present | Mock policy matrix, groups, fake hire CTAs |
| Person and compliance | If DRIVER (or license on person): license/medical + driver sections | FMCSA badges |
| Personal information | `PeopleCorePatch` | — |
| Work history and references | JSON on `people` | Unstored mock flags |
| Documents | `PeopleDocumentsPanel` | — |
| Agreements | `agree_*`; hire packet read-only | Mock agreement catalog |
| Employment and lifecycle | hire/term; suspend/disable/reactivate; terminate vs disable distinct in copy | New hire UI beyond existing API |
| Account and security | `PeoplePersonAccountSections` | Mock MFA flows |
| Roles and access | **`person_roles`** on person; link to Admin for RBAC | Mock addons/module grid |
| Groups | Not configured | — |
| Activity | `listPersonWorkspaceAuditLog` | — |
| Application | `PeopleHireApplicationPanel`; immutable packet | No post-approve packet mutation UI |

**Parity requirement:** Every section in today’s `PeopleWorkspacePage` `PersonDetailView` must remain reachable with the same API behavior after tab split (compensation, driver profile, extension, operational driver, doc requests).

---

## Field mapping

- Employee ID → `employee_number`
- **Job roles** → `person_roles` / `active_role_codes` (not AdminRoles)
- **Lifecycle** → `status` (ACTIVE / SUSPENDED / DISABLED)
- **Employment end** → `termination_date` (Terminated view, not DISABLED)
- Tax → `tax_id_last4` only in UI

---

## Migration and cutover

1. Build alongside legacy until parity (sub-route or toggle — owner choice at execution).
2. Port by **moving** code, not rewriting business logic.
3. Parity checklist before default cutover.
4. Remove legacy layout **last**; keep `/operations/people/:id` stable.

---

## Implementation stages

1. Shell + routes + CSS  
2. Overview + All people + Terminated (employment-ended)  
3. Rail stubs + universal New Hires + RBAC link page  
4. Person blade + cmd bar  
5. Tab port with **full** legacy parity  
6. Parity verification → optional default cutover  
7. Legacy removal only after owner approval on parity report  

---

## Verification

- Browser E2E: every rail link, Terminated vs DISABLED, New Hires labeling, tab parity with legacy.
- No new Hire control in Combined mode beyond current UI.
- **Frontend-only**; no backend changes in this project.

---

## Risks

- New Hires bridge may look driver-heavy until universal application admin exists.
- Terminated view sparse if `termination_date` rarely set — prefer truth over mock counts.
