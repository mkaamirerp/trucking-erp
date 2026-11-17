# RBAC — People, Loads and Trips service-level investigation

> **Status: read-only evidence checkpoint; no code modifications or live tests.** Owner-supplied Claude report dated 2026-11-17, subsequently spot-checked against GitHub `people-slice-1` for high-risk routes. **Finding IDs P1–P8, L1–L5 and T1–T3 are not route-audit checkboxes.** Keep the actual one-route-at-a-time progress in [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md).
>
> **Documentation sync warning:** Claude reported `docs/rbac/casbin.md` and `CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md` absent in its local clone. Both are present on GitHub `people-slice-1` along with the checklist and this document. Confirm the clone/worktree and fetch the latest branch **before** doing the next round of work. No assumption that Claude has synchronized is justified.
>
> **Scope:** People, Loads and Trips only; **Payroll deferred**, as the owner directed. Design authority: [MASTER.md](MASTER.md); working conclusions: [casbin.md](casbin.md); previous static route findings: [CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md](CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md).

**Issue tracking:** [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md) classifies every P/L/T finding into SECURITY, PERMISSION, WIRING, AUDIT, BEHAVIOR or DESIGN. This findings file preserves the evidence, while the issue register tracks unresolved defects/questions and the route checklist tracks individual endpoint coverage.

## 1. Critical distinction: middleware ≠ a full login dependency

The report identifies two different gates on ordinary company endpoints:

- `TenantContextMiddleware` (`app/middleware/tenant_context.py`) resolves company context and, on relevant API paths, requires a valid signed access token with a usable subject; **it does not run the entire `get_current_user` validation**.
- `get_current_user` (`app/deps/auth.py:152+`) verifies the token's tenant against host-derived tenant; loads the tenant user; verifies ACTIVE status, active workspace, and session version; and resolves the workspace role. Omitting this dependency can also omit these protections.

The source was independently checked: the middleware explicitly says workspace status/session parity are enforced in `get_current_user`, not in its membership gate. **An endpoint that lacks `get_current_user` is not automatically public**, since the middleware still requires a valid token; however, it may bypass stronger active-user/session and cross-tenant-token checks. A cross-tenant or suspended-user exploit is **not yet confirmed** and needs controlled testing.

Tenant-specific SQL queries help prevent looking up another tenant's records, but tenant filtering does not authorize *one person* to view another person or a record inside the same tenant.

## 2. People — source findings

| ID | Operation / location | Code-based assessment | Status and remaining verification |
|---|---|---|---|
| **P1** | `GET /api/v1/people/{person_id}/account` — `app/routers/people_account.py:119` | Calls `get_current_user`, but no admin or self-only check; account details include email, phone, access level and status (per report). Tenant-specific person/user lookup | **Role/person restriction absent in inspected handler.** Restricted-user response and response fields still test-pending |
| **P2** | `GET /api/v1/people/{person_id}/account/sign-in-security` — `people_account.py:130` | Calls `get_current_user`; no admin/self filter; delegates to `build_sign_in_security_panel` | **Role/person restriction absent in handler.** Read panel service and precise response fields; runtime outcome test-pending |
| **P3** | `GET /api/v1/people/resolve-login-user/{platform_user_id}` — `people_account.py:105` | Authenticated tenant user can look up a person's local ID; no role/self check | **Code-level scope established;** review intended discoverability/privacy requirements |
| **P4** | Account changes — `people_account.py:144+` | Unlock, suspend, reactivate, remove workspace access and access-level changes call `has_full_access`. Four legacy admin roles allowed; self-action/last-admin safeguards reported | **Active admin gate at route/body.** Do not list these as unguarded or re-audit generic legacy admin logic |
| **P5** | `GET /api/v1/people-documents/{person_id}`; `GET /api/v1/people-documents/{document_id}/files`; `GET /api/v1/people-documents/{document_id}/files/{file_id}/download` — `app/routers/people_documents.py:178,408,430` | **Highest priority.** No `get_current_user`, role or self/owner dependency in these handlers. Tenant middleware + `driver_documents` entitlement apply. Queries check tenant/person/document IDs. `PeopleDocumentFileOut` exposes `storage_key`; download is inline; document-list GET may reconcile and commit | **Verified code-level missing full user/role/person checks.** Verify whether a revoked/suspended token or cross-tenant token succeeds; check token lifetime and file storage exposure in controlled test. Do not call this publicly unauthenticated |
| **P6** | People-document create/deactivate/review/upload — `people_documents.py:196,233,264,346` | `_WRITES` requires `require_full_access_people_documents`, which calls `get_current_user` and `has_full_access` | **Admin gate confirmed in source** |
| **P7** | Core People profile, detail, lifecycle, audit, hire packets, compensation — `people_workspace.py` | All 15 handlers invoke `_require_admin` (four admin roles), plus subscription entitlement | **Admin gate confirmed.** Per-service tenant filters not exhaustively traced |
| **P8** | `GET /api/v1/drivers`, driver detail/summary/assignment hints and `GET /api/v1/driver-phones` — `drivers.py`, `driver_phones.py` | Read routes require tenant authentication but no admin/self gate; report identifies personal and licensing details exposed by driver response types. Writes use legacy admin checks | **Potential cross-person data exposure within tenant.** Determine permitted fields/business need and restricted-user response |

**Important P5 source confirmations:** `people_documents.py` read handlers have only `require_tenant` / `get_tenant_db` dependencies (plus router entitlement). `schemas/people_documents.py` has `PeopleDocumentFileOut.storage_key: str`. `TenantContextMiddleware` states active membership/session parity is handled by `get_current_user`; therefore the normal checks are not present on these reads.

## 3. Loads — source findings

| ID | Operation / location | Code-based assessment | Status and remaining verification |
|---|---|---|---|
| **L1** | Load list/detail, Rate Confirmation PDF, workspace draft PDF — `loads.py:96,322,566`; `load_workspace_drafts.py` | Authenticated tenant member can reach reads without a person-role or field-level restriction at examined layer. Report identifies rate/customer_rate in load schemas, tenant-filtered PDF lookup | **Role/field restriction not found.** Verify draft-PDF lookup scope and response-field rules |
| **L2** | Attach, reparse and save revised Rate Confirmation; edit Load — `loads.py:201,233,272,346` | Uses `require_pilot_capability("loads.records","update")`; when pilot flag is off, gate is a no-op. Service enforces tenant lookup, not role; parse and confirm snapshot lack even the pilot dependency | **Prospective/pilot-only authorization;** actual environment flag still must be confirmed |
| **L3** | `DELETE /api/v1/loads/{load_id}` — `loads.py:633`; `services/loads.py:1824` | No dedicated role check, **but physical deletion is currently blocked unconditionally** by `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED` | **Not an available deletion operation in checked code.** Reassess authorization *before* ever enabling it |
| **L4** | Cancel and mark-ready — `loads.py:427,393` | Authenticated user, tenant/state/concurrency requirements, **no Casbin authorization binding** despite prospective `loads.records.cancel` and `mark_ready` catalog entries | **Missing role check at examined path.** State rules are not role rules |
| **L5** | POD list/upload/download, custody and notes — `loads.py:504,535,546,452,463,598,609` | Authenticated access and tenant/file checks; no current role/person restriction observed in service review | **Code-level role gap**, sensitivity and actual account access still require review |

## 4. Trips — source findings

| ID | Operation / location | Code-based assessment | Status and remaining verification |
|---|---|---|---|
| **T1** | `POST /api/v1/trips/{trip_id}/cancel` — `trips.py:71`; `services/trips.py:2133` | `get_current_user` present, no role check; service checks tenant and completed/cancelled status, but does not require a driver/dispatcher. It receives **no actor ID** and removes open trip loads | **High-priority operational gate/audit question.** Verify whether a separate audit records the actor |
| **T2** | Trip complete — `trips.py:83` and `services/trips.py:2181` | Authenticated tenant user; in-progress state and zero open TripLoads required; actor passed to service for audit, but no role authorization | **State rules exist, role gate absent in reviewed path** |
| **T3** | Custody accept/handoff/final delivery/take, stops and execution-signal; assignment/schedule/movement-plan — `trips.py` and `load_custody_transitions.py` | Actor IDs appear to be audit fields, not driver/dispatcher authority checks. Most transitions lack a role gate, pilot-only routes are no-ops while off | **Assigned-driver/dispatcher authorization unimplemented in reviewed paths**; confirm service variations before broad claim |

**Pilot coverage caveat:** Claude's new report says **28 pilot gates**, while earlier scans reported **21** and **17**, with different definitions. This requires method/path-level reconciliation; none of those figures can be treated as the authoritative denominator.

## 5. Findings answered vs outstanding (remove resolved tasks from active question queue)

### Answered from the inspected source (not a live test)

- **Account-change authorization:** P4 has active legacy admin gates; P6 protects People-document writes; P7 protects core People workspace handlers.
- **Why document READs differ from WRITEs:** P5's three read handlers omit the stronger `get_current_user` and admin/self gates. The browser/session dependency is not equivalent.
- **Current Load deletion behavior:** L3 always rejects physical delete; do **not** list it as a presently executable dangerous mutation.
- **Business-state vs role check:** L4/T1/T2 state validation is present but does not establish permission to perform the action.
- **Own-record gap:** the inspected People/Trips services do not implement MASTER's self-only profile and own-trip rules. Continue mapping specific routes; do not re-run a broad search as if this were unknown.

### Open — targeted follow-up, not another whole-app scan

1. **P5 validation:** what does a suspended/revoked account's still-valid token do, and what does a token from tenant A do on tenant B's host? Determine actual token lifetime. Use controlled, non-destructive requests only after approval.
2. **P1/P2/P8 restricted-role outcomes:** exact response fields and whether a `TENANT_MEMBER` can read another person's account, sign-in panel, driver and licensing data; inspect `build_sign_in_security_panel`.
3. **Trip cancellation audit:** is actor identity recorded anywhere outside `cancel_trip_manual`? Assess whether cancellation of an in-progress trip is correctly authorized and auditable.
4. **Workspace draft PDF:** inspect `get_workspace_draft_pdf_row` for tenant and document scope.
5. **Live enforcement configuration:** local/demo/prod flags have not been checked. Defaults do not prove deployed state.
6. **Membership and self-only business policy:** whether non-admin employees have working sign-ins, and which self-only profile and own-trip pathways are intended (MASTER has target rules, not working enforcement).
7. **Remaining route inventory:** reconcile 432 vs 430, route method/path IDs, plus whether the reported 28/21/17 pilots are distinct route bindings versus calls or policy actions.
8. **UI visibility vs actual security:** verify the frontend's role-based hiding separately; UI is not an authorization gate. Follow only after backend mapping.
9. **Live negative tests:** after approval, run safe read-only restricted-account checks and separate test fixtures for any mutations. **Never run destructive security tests on operational data.**

**Payroll is not on this active list.** It has not started, per owner.

## 6. Tracker integration and implementation boundary

- The master route ledger is **not yet populated**; 432 is still an unverified working number. These findings are **evidence**, not approval to check arbitrary routes `[x]`.
- Once Claude exports the canonical method/path manifest, link affected entries to **P1–P8, L1–L5, T1–T3**. For each, record precise source, active gate, tenant/person scope, state constraints, `TEST-PENDING` or `RISK-OPEN`; then mark an individual checkbox complete *only when its static authorization trace is reviewed*.
- **One important synchronization issue:** ensure Claude updates the correct `people-slice-1` repository/worktree and can read the GitHub-saved RBAC documents. If it cannot, do not silently create conflicting substitute files.
- **No authorization changes approved:** no endpoint edits, policy or flag modifications, database changes, migrations, deployments or live tests as a result of this report.

*Saved to preserve the original finding IDs, independently verified code observations, and remaining uncertainties without prematurely declaring the whole route inventory complete.*
