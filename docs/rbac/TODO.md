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
