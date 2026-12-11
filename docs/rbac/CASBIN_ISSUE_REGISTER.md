# TruckERP — Authorization, Wiring & Security Issue Register

> **Living issue backlog; not a route inventory, implementation authorization, or claim that a vulnerability was exploited.**
>
> **Scope of this checkpoint:** All findings from the owner's Claude **People / Loads / Trips service-level report** (P1–P8, L1–L5, T1–T3), plus relevant earlier cross-module RBAC scan findings not yet resolved. **Payroll is excluded from active investigation** because development has not started. Retain its historical scan in the earlier inventory; do not turn it into active issues here.
>
> **Branch:** `people-slice-1`. This is a snapshot of the code and reports reviewed through November 17, 2026; the latest runtime environment and live access have **not** been tested.
>
> **Linked sources:** [MASTER.md](MASTER.md) (approved requirements), [casbin.md](casbin.md) (architectural findings), [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md) (P/L/T source details), [CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md](CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md) (earlier router/helper scan), [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) (proposed Casbin permissions), and [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md) (eventual one-checkbox-per-route audit). The **issue register is the source of truth for unresolved problems**, while the route checklist tracks whether each route has been investigated.

## How to use the issue list

- **Category:** `SECURITY` = authentication/data-exposure concern; `PERMISSION` = absent/mismatched person or action authorization; `WIRING` = intended gate/policy not connected correctly; `AUDIT` = actor/traceability gap; `BEHAVIOR` = unintended side effect/business behavior; `DESIGN` = documented requirement not implemented; `VERIFY` = unresolved fact requiring inspection/testing.
- **Evidence:** `CODE` = supported by inspected source / the linked detailed source report; `REPORT` = Claude-reported static scan, not yet individually reproduced; `UNKNOWN` = a question, **not** a confirmed defect. The specific consequence or business severity may remain unverified even when missing code is confirmed.
- **State:** `OPEN` = unresolved; `VERIFY` = awaiting bounded validation; `DESIGN` = needs owner decision/approved contract; `DEFERRED` = an inactive feature or condition, not an active exploit; `CLOSED-REFUTED` = original issue disproved by source evidence, **not** a deployed fix; `CLOSED-FIXED` only after evidence of remediation, including required tests. **A route checkbox `[x]` never automatically closes an issue.**
- **Priority** is an **investigation ordering**, not a CVSS score or determination of exploitability. `Urgent` means inspect/contain before activating more permissions or exposing the behavior; it does **not** authorize editing the service.
- **No implementation yet.** Changes to authorization, tokens, storage, role rules, flags, data, migrations or deployments require the owner's permission.

## A. Authentication / private information / security issues

| Issue | Priority | Source | Finding and impacted paths | Evidence / state | Exact remaining question or next action |
|---|---|---|---|---|---|
| **SEC-01** | High | **P5** | Three People Documents read endpoints (`GET /api/v1/people-documents/{person_id}`, `GET /api/v1/people-documents/{document_id}/files`, `GET /api/v1/people-documents/{document_id}/files/{file_id}/download`) **do execute `get_current_user` indirectly** via router-level `require_entitlement("driver_documents")` → `_make_entitlement_dep` → `Depends(get_current_user)`. Their inspected business path **still lacks role and own-person authorization**, so signed-in active tenant members can attempt other people's document reads. | **CODE / OPEN — person-permission issue, NOT missing login**. `people_documents.py:45,178,408,430`; `deps/entitlements.py:47–49`; `deps/auth.py:152+`. No live test. | Define intended own/admin document access, apply eventual Casbin object/action/record scope, and safely validate restricted-member data access. **Do not re-open the withdrawn session/tenant bypass theories without new contrary code evidence.** |
| **SEC-02** | Closed — refuted | P5 | Earlier hypothesis: revoked/suspended/session-version-changed user's unexpired token bypasses full user validation on these document reads. **Incorrect**: router entitlement calls `get_current_user`, which checks active tenant user, workspace status and session version. | **CODE / CLOSED-REFUTED** — `people_documents.py:45`, `deps/entitlements.py:47–49`, `deps/auth.py:90–110,152–186`. Closed from dependency graph, not from live test; no claim about unrelated endpoints. | No active P5 bypass investigation. Reopen only on concrete contrary evidence. |
| **SEC-03** | Closed — refuted | P5 | Earlier hypothesis: a token for tenant A bypasses the host-tenant comparison on these People Documents reads. **Incorrect**: the indirect `get_current_user` dependency performs the tenant-match check. | **CODE / CLOSED-REFUTED** — `deps/entitlements.py:47–49`, `deps/auth.py:170` in the reported snapshot. No successful cross-tenant access demonstrated. | No active P5 cross-tenant-token issue. Reopen only on concrete contrary evidence. |
| **SEC-04** | High | P5 | `PeopleDocumentFileOut` includes internal `storage_key`, returned by People document file-list operations. | **CODE / OPEN** — `app/schemas/people_documents.py` and `people_documents.py:408`. Whether this yields storage access is **not established**. | Review storage identifier exposure and any downstream operation that accepts the key; determine whether clients actually require it. |
| **SEC-05** | High | P1 | A signed-in member can request another person's account details in `GET /api/v1/people/{person_id}/account`: normal login + tenant filter, **no admin/self rule** in handler. Reported fields include email, phone, access level and status. | **CODE / OPEN** — `people_account.py:119`. | Define expected admin-versus-self read access; inspect exact response data; non-admin test pending. |
| **SEC-06** | High | P2 | `GET /api/v1/people/{person_id}/account/sign-in-security` accepts signed-in tenant members without admin/self restriction in handler; security-panel details could be viewed across people. | **CODE / OPEN** (handler), **UNKNOWN** (full data sensitivity) — `people_account.py:130`. | Read `build_sign_in_security_panel` and its response model; confirm intended access and controlled member outcome. |
| **SEC-07** | Review | P3 | `GET /api/v1/people/resolve-login-user/{platform_user_id}` resolves another person's local ID for any authenticated tenant member. | **CODE / DESIGN** — `people_account.py:105`. It may be deliberate; do **not** assume a vulnerability. | Decide whether discoverability must be scoped to self, admin, or a business need. |
| **SEC-08** | High | P8 | Driver list/detail/summary/assignment hints (`drivers.py:104,185,203,340`) have no specific admin/self gate in examined read handlers; report identifies personal/contact and licensing fields. | **CODE (route checks) / OPEN**; exact field exposure based on Claude's report. | Confirm response schemas/tenant scopes and which roles are allowed to see licensing details. |
| **SEC-09** | Review | P8 | `GET /api/v1/driver-phones` lists driver phone data to signed-in tenant members without a specific admin/self gate in examined route. | **CODE / DESIGN** — `driver_phones.py:21`. | Confirm privacy expectations and the minimum roles/fields necessary for dispatch. |
| **SEC-10** | Review | P5 | Sequential numeric person/document/file IDs make enumeration of within-tenant records a consideration when paired with insufficient per-person read checks. | **REPORT / VERIFY** — IDs are numeric; **enumeration abuse not tested**. | Consider under SEC-01/SEC-05 authorization review; do not treat numeric IDs alone as a vulnerability. |

## B. Business permissions missing or incorrectly attached

| Issue | Priority | Source | Finding and impacted paths | Evidence / state | Exact remaining question or next action |
|---|---|---|---|---|---|
| **PERM-01** | High | L1 | `GET /api/v1/loads` and `GET /api/v1/loads/{load_id}` may reveal `rate` and `customer_rate` to any tenant member; no field-level rate policy in examined path, and prospective view pilot is disabled by default. | **CODE/REPORT / OPEN** — `loads.py:96,322`, `schemas/load.py`. | Confirm exact response fields and desired per-person rate visibility. |
| **PERM-02** | High | L1 | Rate Confirmation PDF read `GET /api/v1/loads/{load_id}/rate-confirmation-pdf` has standard login/tenant filtering but no special role/field authorization. | **CODE / OPEN** — `loads.py:566`; file hash and tenant checks reported. | Decide who may read this PDF and align downloads with record/field visibility. |
| **PERM-03** | High | L2 | Revised Rate Confirmation attach, reparse/save and Load update use `loads.records:update` via a **disabled-by-default pilot**. No separate rate-edit authority is currently enforced in the inspected path. | **CODE / OPEN** — `loads.py:201,233,272,346`, `app/authz/enforce.py`. Actual deployment flag **unverified**. | Separate load-general editing from sensitive rate/document editing in the business permission design; verify deployed flag values. |
| **PERM-04** | High | L2 | `POST /api/v1/loads/parse-document` and `POST /api/v1/loads/{load_id}/confirm-document-snapshot` have login/tenant checks but no dedicated active role gate in examined paths. | **CODE / OPEN** — `loads.py:140,369`. | Verify who may parse/confirm business documents and whether other service restrictions matter. |
| **PERM-05** | High | L4 | `POST /api/v1/loads/{load_id}/cancel` and `/mark-ready` enforce tenant and business state, but have **no active capability binding** despite prospective `loads.records.cancel/mark_ready`. | **CODE / OPEN** — `loads.py:427,393`; Load service state rules reported. | Define/correct actor authority; do not confuse status checks with authorization. |
| **PERM-06** | High | L5 | Load POD upload/list/download (`loads.py:504,535,546`) lack per-person or business-role gate in the examined path. | **CODE/REPORT / OPEN** — tenant/file validation does not establish actor permission. | Determine who may upload/view POD and how download policy is enforced. |
| **PERM-07** | Review | L5 | Load custody views/events and notes list/create (`loads.py:452,463,598,609`) allow ordinary signed-in members under the currently examined logic; no role/record-owner gate. | **CODE / OPEN**. | Separate notes read/create and custody read permissions; verify business requirements for each. |
| **PERM-08** | **High** | T1 | `POST /api/v1/trips/{trip_id}/cancel`: `get_current_user` authenticates but no role/assigned-driver/dispatcher gate runs; service blocks completed/already-cancelled state but may cancel assigned/in-progress trip and remove open TripLoads. | **CODE / OPEN** — `trips.py:71`, `services/trips.py:2133`. | Establish proper role and business authority for cancellation; verify effects in safe tests, not production. |
| **PERM-09** | High | T2 | `POST /api/v1/trips/{trip_id}/complete` checks in-progress status/zero open TripLoads and records actor but no business-role or assignment gate. | **CODE / OPEN** — `trips.py:83`, `services/trips.py:2181`. | Define who can complete a trip, separately from state eligibility. |
| **PERM-10** | High | T3 | Trip custody accept, yard handoff, final delivery and take-custody, stop arrival/departure/unload and execution signals lack a verified check that the caller is **assigned driver or authorized dispatcher**. Actor ID is used for events, not permission. | **CODE/REPORT / OPEN** — `trips.py:163+`, `load_custody_transitions.py`. | Check each transition's service-specific rules and compare with MASTER own-trip policy. |
| **PERM-11** | High | T3 | Trip-load add/remove/activate/complete and related operational changes lack a distinct role gate in examined routes. | **CODE / OPEN** — `trips.py:107–160`. | Decide authorized dispatcher/driver operations; confirm service guards. |
| **PERM-12** | High | T3 | Trip creation, assignment, schedule and movement-plan writes are protected only by disabled-by-default dispatch pilot checks rather than active business-role authorization. | **CODE / OPEN** — `trips.py:39,431–475` and dispatch enforcement dependency. | Verify live flags, then map each action to correct permissions; keep existing state validation. |
| **PERM-13** | Review | T3 | Trip list/detail and Dispatch board reads do not enforce driver-owned trip restrictions in reviewed path. | **REPORT/CODE / DESIGN** — `trips.py:397,418`, `dispatch.py`. | Plan SQL filtering and detail check parity for driver access rather than post-fetch UI hiding. |
| **PERM-14** | High | L1 | Workspace draft Rate Confirmation PDF `load_workspace_drafts.py:168` is reported to require login only; **`get_workspace_draft_pdf_row` tenant filtering not confirmed**. | **REPORT / VERIFY**. | Inspect the exact draft lookup query, owner/tenant scope and download response. |

## C. Wiring / coverage / business-process / audit issues

| Issue | Category | Priority | Source | Finding | Evidence / state | Next action |
|---|---|---|---|---|---|---|
| **WIRE-01** | WIRING | High | L2, T3, pilot scan | Loads/Dispatch Casbin gates exist but are **disabled by default**. Reported gate counts differ (**17 / 21 / 28**) because scan coverage/definitions differ. | **CODE** (source default), **UNKNOWN** (deployed settings) / VERIFY. | Reconcile method/path manifest and environment-specific flag values. **Do not enable flags as a test.** |
| **WIRE-02** | WIRING | High | L4, L5, T1–T3 | Proposed Casbin resources/actions **do not reliably bind to the corresponding routes**: cancel, mark-ready, complete, custody, notes, POD, Rate Confirmation view and other operations may bypass catalog intentions even if pilots become active. | **CODE/REPORT / OPEN**. | Route-by-route object/action binding matrix; distinguish a missing Casbin *object* from a missing *gate*. |
| **WIRE-03** | WIRING | High | L2 / prior policy scan | Rate Confirmation modifications are coupled to generic `loads.records:update`, which cannot express the owner's **rate-edit denial while load editing remains allowed**. | **CODE / DESIGN**. | Propose separate capability/field-level enforcement only after reviewed contract. |
| **WIRE-04** | WIRING | High | Prior RBAC audit | Stored Roles & Permissions matrix (33 items), Fuel names and Casbin 37-object prospective policy are **different vocabularies and enforcement paths**. Matrix storage does not automatically feed Casbin, and its enforcement flag is disabled by default. | **CODE/REPORT / OPEN**. | Map stored policy → canonical Casbin resource/action → actual routes. Verify live settings. |
| **WIRE-05** | WIRING | Review | Nov 17 route manifest | Claude's FastAPI introspection at `a229ab4` returned **444 production-like method/path entries and 451 with 7 conditional dev routes** (not 432). 430 remains unreproduced. Claude's **raw runtime manifest** remains in its scratch directory; a **separately reconstructed 451-row source-derived ledger now exists in the tracked checklist** (matching counts and method breakdown, but not yet compared line by line). | **REPORT / OPEN** — 444: 373 distinct paths, 0 duplicate method/path keys; 440 router entries + 4 direct routes, excluding four framework paths and static mount. | Compare the tracked **451-entry source-derived ledger** with Claude's actual FastAPI export row-by-row, then trace each route's HTTP and Casbin checks before checking it off. |
| **WIRE-06** | WIRING / BEHAVIOR / PERMISSION | **High** | P7 + Nov 17 route manifest | **Wrong endpoint function registered** for `POST /api/v1/people/{person_id}/request-documents`. The `@router.post` decorator is attached to helper `_public_request_base_url` instead of `request_person_documents_from_people`. The latter contains the intended admin guard, document-request batch creation and email logic but is unreachable through this route. The registered helper returns a string incompatible with the declared response model, so failures are expected but **not live-tested**. | **CODE / OPEN** — `people_workspace.py:560–572`; router-level `admin_sensitive` entitlement already invokes `get_current_user`. **Not anonymous-public; no proof of data leakage.** | Owner-approved repair later: move the decorator immediately above the real handler, preserve existing business logic, add registration test for endpoint identity plus 403 test for non-admin and normal-path test. **No code edit authorized.** |
| **AUDIT-01** | AUDIT | High | T1 | `cancel_trip_manual(db,tenant_id,trip_id)` receives **no actor identity**, unlike trip completion. Claude did not check for audit elsewhere. | **CODE** (function signature), **UNKNOWN** (complete audit chain) / VERIFY. | Search event/audit writers for cancellation; confirm end-to-end actor attribution and intent. |
| **BEH-01** | BEHAVIOR | Review | P5 | The GET People-document list handler may reconcile accepted documents and **commit database changes during a read**. | **CODE / OPEN** — `people_documents.py:178–192`. | Determine intended reconciliation trigger and read-idempotency implications; keep separate from access control. |
| **DESIGN-01** | DESIGN | High | P1/P5/P8/T3 | MASTER target **self-profile / driver-own-trip** access is not implemented by current general read paths; an employee's login, People identity and assigned records need an explicit mapping. | **CODE/REPORT / DESIGN**. | Define owner-approved self-only and dispatcher behavior, including list/detail/file filters. |
| **DESIGN-02** | DESIGN | High | L1/L2 | **Sensitive-field restrictions** (e.g. customer rate or Rate Confirmation editing) are not expressed by the coarse role/pilot checks. | **CODE/REPORT / DESIGN**. | Separate data-area permission, record ownership, field visibility and field write authorization. |
| **DEFER-01** | WIRING | Deferred | L3 | `DELETE /api/v1/loads/{load_id}` currently lacks a dedicated role gate **but the service unconditionally refuses physical deletion** with `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED`. | **CODE / DEFERRED** — `services/loads.py:1824+`. **Not a live physical-delete vulnerability.** | Before any future enablement, decide and implement explicit authorized delete policy; no present remediation to a blocked operation. |

## D. Findings in the report that are **not open defects**

These must remain documented so future agents do not regenerate false positives:

| Source | Verified protection / known behavior | Interpretation |
|---|---|---|
| **P4** | People account unlock, suspend, reactivate, remove and access-level writes use `has_full_access`; self-change and last-admin guards reported. | **Existing admin protection**; not an unguarded-write issue. |
| **P6** | People document create, deactivate, review and file upload use `_WRITES` → `get_current_user` + `has_full_access`. | **Existing admin protection**; issue is the asymmetric read side (SEC-01). |
| **P7** | All 15 inspected People workspace handlers call `_require_admin`. | **Existing admin protection**; self-only profile read remains an unimplemented requirement (DESIGN-01). |
| **L3** | Physical Load delete always raises a disabled-operation error. | Recorded as **DEFER-01** so its missing future role gate is not lost, but do not claim deletion currently works. |
| **Middleware / tenant filtering** | Middleware requires a signed token on tenant routes, and inspected service queries filter tenant IDs. | Good baseline; **not** proof of per-person or full session validation on every route. |
| **Business-state checks** | Loads/Trips validate status, locks, concurrency and related records. | Valuable operational safeguards, **not** user authorization. |

## E. Unanswered verification questions — attached to issues, not repeated as new defects

| Question from Claude | Existing issue(s) | What would close this question? |
|---|---|---|
| Can ordinary `TENANT_MEMBER` get account/security/driver details? | SEC-05, SEC-06, SEC-08, SEC-09 | Confirm response models, exact role and ownership logic; controlled non-admin GET if authorized |
| Are People-document reads missing session or host/tenant-token validation? | SEC-02, SEC-03 | **CLOSED-REFUTED for these routes** — the entitlement dependency invokes `get_current_user`. No further targeted work unless new contradictory evidence. |
| What additional sensitive fields are in `build_sign_in_security_panel`? | SEC-06 | Read service and response model |
| Is a trip cancel actor audited elsewhere? | AUDIT-01 | Inspect all relevant audit/event writers |
| Does `get_workspace_draft_pdf_row` enforce tenant scope? | PERM-14 | Read query helper and its callers |
| Do ordinary non-admin employees have working sign-ins in practice? | DESIGN-01; SEC-05 and related | Check identity/account assumptions with authorized non-secret evidence |
| Are UI screens hiding controls by role, and does that match the backend? | WIRE-02, WIRE-04 | Frontend scan after canonical backend mapping; never treat hidden control as API authorization |
| What Casbin/stored-matrix flags are **actually** enabled in local/demo/prod? | WIRE-01, WIRE-04 | Permitted read-only environment inspection; do not assume defaults |
| Which source routes are fully accounted for? | WIRE-05 | Reconciled registered-route ledger, one entry per method/path |
| Are own-record driver restrictions correctly enforced? | DESIGN-01, PERM-10, PERM-13 | Actor/person/driver assignment analysis and list/detail parity tests |

## F. Earlier route-scan risk backlog — **not** proven by the new service report

These were raised in the **earlier** 430-route scan and helper audit. Keep them visible until their service-level checks are examined one by one; **do not call them confirmed exploits**.

| Issue | Module(s) | Reported concern | Evidence/state |
|---|---|---|---|
| **BACK-01** | Brokers / Customs Brokers | Signed-in CRUD, archive/unarchive and contact edits without obvious role gates (33 + 11 reported route counts). | **REPORT / VERIFY** — service rules and actual authorized users not yet traced |
| **BACK-02** | Trucks / Trailers / Terminals | Several create/edit operations lack explicit admin gates in routers; equipment confirmation has separate legacy admin helper. | **REPORT / VERIFY** — source route counts disputed |
| **BACK-03** | Tolls | Uploads, reviews and manual entries may be restricted only by `admin_sensitive` company entitlement, not individual role permission. | **REPORT / VERIFY** |
| **BACK-04** | Email Threads | Inbox, pull, draft and intake-review operations may rely on `email_inbox` entitlement but lack person-specific authorization. | **REPORT / VERIFY** |
| **BACK-05** | Load Lab / Drafts | Some upload, learning and promotion paths have no role gate or only disabled pilot; caller-ID is not established as ownership. | **REPORT / VERIFY** |
| **BACK-06** | Platform, public applicant/webhooks | Platform-key/session reports conflict in parts; public/token routes need their proper token/actor check validated, not ordinary user RBAC. | **REPORT / VERIFY** |
| **BACK-07** | Dev tools | Sources appear conditionally mounted in dev/CI; verify real mount state without treating development-only paths as production-accessible. | **REPORT / VERIFY** |

## G. Issue resolution rules and checkpoints

1. When Claude maps routes, **link each route entry to all matching IDs above**. One route can have multiple issues, and one issue can span several routes. Completing a route's investigation checkbox must **never close an open problem**.
2. When an unanswered fact is settled, update its issue **in place**, with exact source/line or non-destructive test evidence, date and branch revision. Do not create duplicate issues for the same underlying cause; retain original P/L/T IDs for traceability.
3. Distinguish a documented requirement/design decision from a verified vulnerability. Do **not** assign implementation priorities solely by number of endpoints.
4. For an actual fix, record the exact PR/commit, tests including denied paths, environment verification and owner's acceptance before marking **CLOSED**. If a risk is accepted or a feature deferred, say so explicitly.
5. Keep `MASTER.md` unchanged unless the owner approves an architectural decision. **No current fix or testing has been approved by this register.**
6. Payroll remains **excluded from active issue triage** until its development starts; its registered paths will be counted as `DEFERRED` in the master route ledger.

### Checkpoint: initial consolidation

- **People/Loads/Trips report:** all **P1–P8, L1–L5, T1–T3** are represented, including protected findings and disabled Load deletion.
- **Tracked issue IDs:** 10 SECURITY (including **SEC-02 and SEC-03 closed-refuted**) + 14 PERMISSION + 6 WIRING + 1 AUDIT + 1 BEHAVIOR + 2 DESIGN + 1 DEFERRED = **35 entries**, plus **7 earlier-scan backlog entries** = **42 distinct issue IDs**. Keep closed/refuted history instead of deleting it.
- **State:** no application changes, flags toggled or endpoints exercised.
- **Nov 17 correction checkpoint:** SEC-01 corrected to missing own-person permission (not missing authentication); SEC-02/SEC-03 closed-refuted from entitlement dependency graph; WIRE-06 added for wrong request-documents handler; WIRE-05 updated to 444/451 registered baseline; a 451-row **source-derived** route checklist has since been populated (runtime row-parity still pending). No application fixes or live tests.
- **Next update:** import source route ledger and link issue IDs next to individually reviewed endpoints.


## November 19 supplemental backlog (consolidated from TODO.md)

**Reading rule:** the original supplemental document below is retained verbatim, including its historical title and self-references. Its instruction to reconcile against the issue register refers to this document's earlier sections. No issue is closed or reclassified by this move.

The following original task text is preserved without changing IDs, decisions or closure status. Reconciliation of overlapping IDs with the earlier register remains open; do not count overlapping tasks as separate confirmed defects.

# TruckERP RBAC — TODO: November 19 Design and Security Findings

**Branch:** `people-slice-1`  
**Status:** OPEN / VERIFY / DESIGN — documentation only; **not** implementation approval  
**Related:** [Assessment](RBAC_ASSESSMENT_CLAUDE_REVIEW_2026-11-19.md) · [Route classification](ROUTE_CLASSIFICATION_REPORT_2026-11-19.md) · [MASTER](MASTER.md) · [Existing issue register](CASBIN_ISSUE_REGISTER.md)

> This TODO supplements—not replaces—the existing `CASBIN_ISSUE_REGISTER.md`, which remains the issue source of truth. Match these tasks to existing issue IDs and update that register **in place** in a later owner-approved reconciliation. No remediation, activation, deployment, migration or operational testing is authorized by creating this list.

## P0 — Security and correctness before Casbin rollout

- [ ] **RBAC-NEW-01 | WIRING / VERIFY:** Reconcile the **426 prod / 433 dev-test** route counts in the November 19 report with the older **444/451** ledger in `CASBIN_ISSUE_REGISTER.md` (WIRE-05). Compare from a frozen branch commit and runtime configuration. Obtain/preserve Claude's missing **426-row scratchpad CSV** or regenerate the full exact method/path manifest. Do not infer from totals.
- [ ] **RBAC-NEW-02 | WIRING / CODE:** Tighten `tests/test_authz_route_coverage_guard.py`: `DENIED_PREFIXES` can count future unbound operations under an existing prefix as “accounted.” Require exact method+full-path classification, track environment-specific routers, and fail CI when a new protected operation is unclassified. Runtime gate fail-closed is **already built when ON**; do not recreate it.
- [ ] **RBAC-NEW-03 | PERMISSION / REPORT:** Triage the report's **189 unbound routes** (107 sign-in-only, 81 role/platform protected, one pilot dependency) and the **90 bound but sign-in-only** operations. Do not equate “bound” with enforced. Prioritize high-impact pay-entry void/edit, Loads/POD/Rate PDFs, Brokers/Customs/Email, People lifecycle, RBAC administration, Dispatch. Link existing BACK-, PERM-, WIRE- issues.
- [ ] **RBAC-NEW-04 | PERMISSION / CODE:** `stored_policy_decision()` in `app/authz/access_policies/enforcement.py` immediately allows admin roles, and `resolver.py` ignores admin limits. Decide and test personal-deny precedence for tenant admins; distinguish system/platform recovery from blanket tenant-admin permission bypass. Keep tenant and business-state checks.
- [ ] **RBAC-NEW-05 | WIRING / VERIFY:** Verify exact stored policy → Casbin behavior and fallback semantics. `model.conf` **already** has deny-overrides-allow but exact subject/resource/action matching, with no `g` role inheritance or `fuel.*` wildcard. Do not implement Claude's illustrative policy rows without mapping/adapting the model.
- [ ] **RBAC-NEW-06 | SECURITY / VERIFY:** Verify operational authorization and record/field safeguards for every sensitive read, list, export, search, report, PDF and download. Include payroll/compensation and customer/carrier rates. Define who may view own People records. Track related SEC- and PERM- issues.
- [ ] **RBAC-NEW-07 | BEHAVIOR / CONFLICT:** Resolve contradiction: November 19 report calls `DELETE /loads/{id}` a hard delete while existing issue register `DEFER-01` says physical deletion unconditionally raises `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED`. Inspect current handler/service path before labelling a current deletion vulnerability; use only owner-approved safe tests.
- [ ] **RBAC-NEW-08 | SAFETY / VERIFY:** Establish a non-destructive full-route shadow comparison approach and cutover test plan; retain legacy checks until expressly approved; verify switch state per environment read-only. Do **not** switch enforcement ON or create test business transactions without approval.
- [ ] **RBAC-NEW-09 | SECURITY / VERIFY:** Preserve explicit separation of tenant public/auth, self-service, applicant-token, platform-session, verified webhooks.

## P1 — Authorization model before UI or backend changes

- [ ] **RBAC-NEW-10 | DESIGN:** Specify one canonical **WHO** identity mapping (People person vs tenant member vs platform principal), business job roles independent of app access, and one-primary-plus-add-on access policy assignments. No accidental role-to-access auto-grant.
- [ ] **RBAC-NEW-11 | DESIGN:** Document allow/deny conflict ordering across multiple policies, personal grants, personal denies, global/organizational restrictions and tenant boundaries. Ensure an individual deny wins against all role grants, including selected admin scenarios.
- [ ] **RBAC-NEW-12 | DESIGN:** Define function-level catalog `module.resource.action`, grouping multiple API operations by actual business semantics. Make final Process/Approve/Finalize/Cancel/Confirm etc. distinct. Fuel's coarse review/manage mapping must be explicitly decomposed. No automatic HTTP-verb mapping.
- [ ] **RBAC-NEW-13 | DESIGN:** Specify backend record scope for **All / Own / Assigned** where valid, with clear assignment relationships and consistent filtered list/detail/export/download behavior. Decide if personal per-function scope **caps** may safely narrow inherited scopes; never widen through a cap; test multiple-policy intersections.
- [ ] **RBAC-NEW-14 | DESIGN:** Define protected **field groups** (customer rate, carrier pay, compensation etc.), canonical view/edit functions, and response/serialization/export/PDF/search restrictions. Do not rely only on UI hiding or leaking a sensitive field in another representation.
- [ ] **RBAC-NEW-15 | DESIGN / SECURITY:** Specify expiry on **policy assignments** and optional personal temporary grants, including immediate decision-time enforcement, audited renew/revoke, UTC/time conventions, cleanup as maintenance, and cache invalidation. Inspect `app/authz/enforce.py` cached pilot enforcer and any per-request/member policy caching.
- [ ] **RBAC-NEW-16 | SECURITY / DESIGN:** Define delegated administration (authority to **grant** vs permission to **use**), prevention of self-elevation, allowable policy/scopes, owner approvals for sensitive escalation, last-admin recovery and audit. Do not allow a generic admin bypass.
- [ ] **RBAC-NEW-17 | DESIGN:** Effective Access explanation API must use canonical backend decision logic and show source policy/individual rule, grant/deny, scope, expiry and reason. Avoid frontend re-implementation.
- [ ] **RBAC-NEW-18 | DESIGN:** Decide whether ordinary shared policies are grant-only and what centrally managed system-level forbids are necessary; avoid unreviewable policy interactions.
- [ ] **RBAC-NEW-19 | DOCS:** Compare `docs/rbac/MASTER.md` built-status sections against current implementation. Keep approved architecture intact, but reconcile stale lines **only after review/approval** (gate attached to every API route, legacy/store/role fallback, flag state, route counts and shadow rollout).

## P2 — Interface after owner model decisions

- [ ] **RBAC-NEW-20 | UI / DESIGN:** Adapt approved V6 inside **People → already-selected person → Roles & access**. Show three administrator-facing sections: derived module/navigation grouping, business functions, scope/protected data; no redundant `module.open` authorization requirement.
- [ ] **RBAC-NEW-21 | UI / DESIGN:** Keep primary/add-on policy assignments, explicit whole-module personal denial backed by function-deny semantics, audit and time-boxed assignments/grants, and effective-access explanation; no fake live state or extra People/Users directory.
- [ ] **RBAC-NEW-22 | PROCESS:** Get owner decisions on scope per action, admin deny exceptions, expiry types, grant delegation, fields/actions catalog and migration sequence before authorizing a V7 mockup or implementation.

## P1A — Owner-approved role-builder direction (2026-11-19)

- [ ] **RBAC-NEW-23 | CODE/UI INVENTORY:** Locate and inspect the **already-existing Roles & Policies page**, its actual frontend route, components, policies API, matrix and save logic. Preserve it as the canonical **company-wide shared role template builder**; do not create a second editor. Verify what really works versus what is unwired.
- [ ] **RBAC-NEW-24 | CATALOG / HIGH:** Reconcile the current full production route manifest with the November 19 ~426-operation report; classify each protected business operation into a human-readable **module → action → scope/field group** permission, and preserve a complete **route-to-business-permission** crosswalk. Group routes by functions, not one UI checkbox per API. Separately classify public, auth, applicant-token, platform, self-service and developer-tool routes.
- [ ] **RBAC-NEW-25 | POLICY BUILDER:** Plan a three-layer presentation **inside the existing Roles & Policies page** with available functions from *all* TruckERP modules (Fuel, Tolls, Dispatch, Loads, Payroll, ELD, People etc.). Owner may freely name roles and select any permitted cross-module combination. Verify template edit propagation to all attached people, except individual restrictions, with audit.
- [ ] **RBAC-NEW-26 | WHO/ONBOARDING/PEOPLE:** Reuse **People → selected Person → Roles & access** for attaching multiple shared roles and restricting inherited actions **for that one Person**; ensure roles can be chosen in the existing Onboarding final-approval flow. No duplicate job role / application type for access policies.
- [ ] **RBAC-NEW-27 | GM/OWNER CONFLICT:** Preserve Owner Admin complete company-operational authority. **GM / Company Admin is owner-configurable and individually restrictable**. Investigate and design removal of the current broad legacy `is_tenant_admin` / stored-policy admin short-circuit **without accidentally changing Owner recovery, tenant isolation or business rules**. Do not assign technical superuser status merely because an access policy is named Company Admin.
- [ ] **RBAC-NEW-28 | TESTS:** Plan negative tests for shared template edits, person-level override precedence across several assigned roles, restricted GM, account/person mapping, sensitive field-group access and each route's enforced permission; keep gate disabled until safe rollout approved.

## P1B — Demo-defined starter roles and tenant provisioning (2026-11-19)

- [ ] **RBAC-NEW-29 | OWNER/DEMO CONFIG:** Build and approve the **initial standard role-template library and exact permission sets** using the demo's existing Roles & Policies editor and the verified business-function catalog; do not invent fixed Dispatcher/Payroll/Fuel/GM permissions ahead of demo review. Record a versioned reference snapshot.
- [ ] **RBAC-NEW-30 | PROVISIONING/CODE:** Audit tenant creation/provisioning and existing `seed_system_policies` / `seed_system_policies_async` behavior; ensure every new tenant receives the approved standard role templates **with their permission cells**, tenant-local IDs and safe idempotent provisioning. Investigate existing-tenant backfill separately; do not overwrite existing policies.
- [ ] **RBAC-NEW-31 | LOCKED-SEED CONFLICT:** Current `RbacPolicy.kind=system` templates are **locked** in `rbac_admin_service._policy_locked`, while the Owner requires **tenant-editable provisioned starter roles**. Design and owner-review a safe baseline/template-copy or equivalent tenant-editable approach that retains protected Owner authority and prevents edits leaking across tenants.
- [ ] **RBAC-NEW-32 | UPGRADES/TESTS:** Define versioning, provenance and upgrade behavior for approved starter templates; product release/update must never silently reset tenant customizations. Test per-tenant isolation, repeated provisioning, shared role updates reaching assigned people, preserved personal denies, Onboarding selection and owner recovery.

## Approved migration direction — replace locked tenant starter roles (2026-11-19)

- [ ] **RBAC-NEW-33 | DECISION IMPLEMENTATION:** Replace tenant-side immutable `kind=system` starter-role behavior with editable tenant-owned provisioned roles. Preserve a separate versioned product/demo template source. Audit `rbac_admin_service._policy_locked`, model `kind`, cloning, role update/delete, policy assignment references and seeding paths before altering behavior.
- [ ] **RBAC-NEW-34 | MIGRATION / TENANT SAFETY:** Define and test migration/backfill for existing tenant policies, including preserving assignments, individual limits, names, custom edits, IDs/references and audit; avoid duplicate roles and avoid overriding customizations on provision retries or upgrades.
- [ ] **RBAC-NEW-35 | END-TO-END:** Verify Owner can freely configure tenant roles across catalog modules, newly provisioned roles are editable, changes propagate only to people assigned within that tenant (subject to personal restrictions), and GM/Company Admin never inherits protected Owner authority by name. Include negative cross-tenant and escalation tests.

**Decision status:** Owner approved replacing the old locked tenant starter-role rule with the new editable-per-tenant architecture. This resolves the design choice noted in RBAC-NEW-31; implementation and migration remain open. No code change is implied.

---

## Evidence and closure criteria

For each task: identify exact file/function and branch commit; distinguish **CODE**, **REPORT**, **UNKNOWN**; note the owner decision, proposed change, negative tests, sensitive-data handling and deployment verification. Never mark a defect fixed merely because a route is inventoried or a UI option exists. Do not silently migrate older conflicting observations into confirmed bugs.
