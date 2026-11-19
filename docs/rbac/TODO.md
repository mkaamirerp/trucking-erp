# TruckERP RBAC — TODO: November 19 Design and Security Findings

**Branch:** `people-slice-1`  
**Status:** OPEN / VERIFY / DESIGN — documentation only; **not** implementation approval  
**Related:** [Assessment](RBAC_ASSESSMENT_CLAUDE_REVIEW_2026-11-19.md) · [Route classification](ROUTE_CLASSIFICATION_REPORT_2026-11-19.md) · [MASTER](MASTER.md) · [Existing issue register](CASBIN_ISSUE_REGISTER.md) · [Dev tools](DEV_TOOLS_ACCESS_NOTE.md)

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
- [ ] **RBAC-NEW-09 | SECURITY / VERIFY:** Preserve explicit separation of tenant public/auth, self-service, applicant-token, platform-session, verified webhooks and dev tools. Confirm developer diagnostics are excluded from production and subject to Admin/System-only security design in permitted environments; link `DEV_TOOLS_ACCESS_NOTE.md`.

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

## Evidence and closure criteria

For each task: identify exact file/function and branch commit; distinguish **CODE**, **REPORT**, **UNKNOWN**; note the owner decision, proposed change, negative tests, sensitive-data handling and deployment verification. Never mark a defect fixed merely because a route is inventoried or a UI option exists. Do not silently migrate older conflicting observations into confirmed bugs.
