# RBAC / Access — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** RBAC centrally enforces tenant, effective role and per-person deny precedence, action, record/field scope at API/service/job level. A department name is not automatic authority; owner may explicitly grant Payroll user source correction capability, but corrections must invoke owning domain validation/audit. Workflow approval and authorization are separate gates. Audit route enforcement flags and bypasses against live code (do not assume catalog entries are active); see AGY P1-02 and database audit.



**Status:** Foundation rules (owner decision 2026-11-16). Detailed policies are added as modules are built; this file is the only RBAC authority. Merged from the Casbin decisions (2026-10-15) and the owner's RBAC design discussions (2026-11-02 … 11-09). Older RBAC docs are deleted (git history only).

---

## 1. Fundamental rule

**Casbin is the only authorization engine.** Every permission check goes through Casbin (`app/authz/`). No second permission system, no hand-written role checks for new work.

The stored-policy RBAC built without Casbin (`app/authz/access_policies/`, the old `rbac_policy_enforcement` switch (merged into `casbin_enforcement`)) is **legacy** — see `TODO.md` (RBAC). Its ideas are kept below; its code is not the foundation.

### Owner decision — separate HTTP security from user authorization (2026-11-17, clarified)

**One permission engine: Casbin. Every user-permission decision in TruckERP must be evaluated through the central Casbin authorization layer (`app/authz/`).** A module must not invent a separate RBAC/permission evaluator, hard-code a second role matrix, or treat a feature subscription as permission for an individual. This is a requirement for **permission-bearing operations**, not an instruction to put a Casbin call on every technical HTTP request.

**Two distinct, complete audit checklists:**

| Checklist | What it verifies | Who owns the decision |
|---|---|---|
| **HTTP / authentication / security** | Route registration, credentials/login, token and webhook signature validity, active account and session version, tenant-host match and membership, entitlements, rate limits, input/security controls and correctly scoped public endpoints | Auth middleware/dependencies and other security controls, **not Casbin instead of authentication** |
| **User authorization / permissions** | Who may open a protected page/module; list, read, view or download records; create, edit, update, delete, cancel, approve, reject or perform any other protected action; access sensitive fields; act on assigned/own records; manage users and permission settings | **Casbin only**, enforced by the backend and reflected in the UI |

**For every registered HTTP method + full path**, the route inventory must record the HTTP/security checks and explicitly classify whether it performs a **user-permission decision**. If yes, map its principal, tenant/domain, resource/object, action and record/field scope to Casbin; a missing/bypassed/disabled Casbin decision is a **wiring or authorization issue**, not a completed migration. If no, document the **reason and independent security control**: examples include credential verification during login, token issuance/refresh/revocation, health/docs, genuinely public signup, and verified machine-to-machine webhook processing. These routes are still in the **HTTP/security checklist**; being public or technical is **not** permission to skip authentication/signature controls when they apply. Do not misclassify a protected applicant, platform, or machine-initiated business action as “technical” to avoid authorization.

**Login is authentication, not a normal Casbin grant:** credential verification, account status/suspension, session invalidation and cross-tenant token checks happen in the security layer. Once a user acts in the application, **Casbin determines what the authenticated user may access or do**. Both checks are required where applicable. A login may succeed while a subsequent business action is denied. Casbin does not make unsafe tokens safe and must not silently replace `get_current_user`.

**People → Access / Roles & Permissions is the policy-management interface, not a second engine.** A person's base policy, add-on policies, per-person denials, record/field limits and auditing must drive the **same effective Casbin decisions** enforced on protected backend operations. Job roles (Driver, Dispatcher, etc.) describe work and do not automatically grant access. Frontend page/menu/button visibility should reflect those decisions, but hiding an interface element is **never sufficient authorization**.

**The application/business layer remains in force:** load/trip state transitions, driver assignments, custody, concurrency, document validation, audit and other domain rules still govern **whether a permitted operation is valid**. For example, trip cancellation requires (1) a valid authenticated tenant principal, (2) **Casbin permission to cancel that trip**, and (3) the Trip service's cancellation/state rules. Business rules may be stricter than permission grants. Database list/search/download responses must enforce the same record/field scope as individual-detail authorization; Casbin does not automatically add SQL filters.

**Default deny on protected actions:** absent principal mapping, absent policy, unknown action, missing subject/tenant context or failed authorization must not grant access. Explicitly classify non-permission routes; do not use a blanket “public” or “logged in” fallback for business operations.

**Rollout and scope:** this is the **approved target architecture**, not a statement that all routes already use Casbin. Enumerate and reconcile the complete registered-route manifest; keep two separately tracked checklists and the independent [issue register](CASBIN_ISSUE_REGISTER.md). Preserve existing protections during controlled migration, compare decisions in shadow mode, and require owner-approved activation and negative tests before removing legacy gates. **Payroll remains deferred from the present investigation**, but future Payroll permissions follow the same rule.


### F16 commercial restrictions and the Casbin switch

ChatGPT interpreted “ok do this part of the casbin” as implementation permission and pushed d31fa9a0. On 2026-12-15 the owner clarified that this ChatGPT workflow is discussion and documentation only. Preserve the implementation history and tests below as evidence of work performed, without treating that earlier interpretation as continuing authorization. This documentation correction does not revert application files.

**Prepared HTTP safeguard.** `route_capability_gate` checks the trusted server `access_mode == "read_only"` before the global Casbin switch. Unknown actions, operational writes, operational GET actions and unclassified routes are denied. Administrator roles cannot bypass this restriction. The initial exact route list is in [workspace_restrictions.py](../../app/authz/workspace_restrictions.py). Approved historical reads must still pass the existing centralized permission evaluator even when global rollout is off. Existing handler checks, tenant scoping and object/field restrictions continue to run. Session and recovery exceptions are exact method/path pairs with their existing authentication controls. Workspace creation and public operational routes receive no blanket exemption.

**Activation remains open.** The current workspace classifier does not emit `read_only`. This change supplies the HTTP enforcement consumer for the future authoritative billing decision. It does not convert existing suspended, closed or setup companies to an archive, change the global switch, or implement subscription expiry. Before activating commercial read-only access, billing must supply a fresh trusted decision, middleware and authentication must support that mode, historical entitlements and the full archive route inventory must be reconciled, and background jobs, OAuth returns and transaction-time exceptional writes must enforce the same decision. The final-payroll and custody exceptions remain governed by their owning domains. F16 is therefore **PARTIAL**, with the HTTP foundation prepared and end-to-end activation pending.

**Scope and verification.** The application changes are limited to `app/authz/route_gate.py` and the new restriction module. Tests live in `tests/test_workspace_restrictions.py`. No tables, configuration, billing state, business handlers or email code change. Baseline was repository `26c353f7`. The initial new guard tests reproduced failures against its unchanged gate. The final 20 tests passed in an isolated Python environment with real FastAPI requests and the repository route catalog. Database setup, authentication and permission evaluation were replaced with test doubles. The available FastAPI was 0.141.1, versus the repository pin 0.136.1. These results do not verify the real Casbin policies, database behavior, full application route attachment, live subscription transitions or deployment. Run the repository authorization suite and integration matrix in its pinned environment before release. Reverting the two application files restores the earlier HTTP behavior.


---

## 2. Words

- **Access** (this module) = what a person may see and do in the app.
- **Job role** = `person_roles` (DRIVER, DISPATCHER, …) — what the person does at work. A job role **does not** grant access by itself. See `docs/people/MASTER.md`.
- **Policy** = a named set of permissions (e.g. "Dispatcher – standard").

---

## 3. Basic policy rules (standard)

1. **Access is managed on the person, in People.** There is no separate Users page. Everyone in People can have a login.
2. **Named policies.** Built-in (system) policies are locked; a company copies one to make its own.
3. **Each person = one base policy + optional add-on policies** (e.g. Dispatcher + "Fuel – View").
4. **Per-person "taken away" list always wins** (e.g. remove rate editing). Deny beats allow.
5. **Levels:** each data area is **None / View / Edit**; actions are on/off switches. Some actions are locked (e.g. delete load).
6. **Field-level** control is a separate area (e.g. a dispatcher may edit a load but not the customer rate).
7. **Own records:**
   - **Basic (self) policy:** see own profile; edit own phone, email and address only.
   - **Driver:** sees only his own trips; status actions only (accept, reject, arrived, loaded). Cannot pick up unassigned loads or assign himself.
   - Only admin / dispatcher policies assign, schedule and override trips.
8. **Default deny.** No matching allow = no access. Unknown role/person, missing or broken policy = deny. Never fall back to allow.
9. **Company isolation comes first.** The tenant is fixed by the host and login before Casbin runs; a permission in one company never applies in another.
10. **Every permission change is audited** (who, when, old → new).
11. **Rollout is module by module:** shadow comparison first, then an on/off switch per module.

---

### Owner clarification — Onboarding is the access-assignment entry point (2026-11-19)

**This clarification supersedes the standalone "pre-login policy assignment" question previously inserted here. Do not introduce a second post-login permission approval or an independent hire-versus-access activation choice.**

- **One ordinary company-entry workflow:** A person joins through **Onboarding**. The company selects the job role/application type and determines that person's intended software access policies during onboarding review, **before final approval**. Job roles (`person_roles`) and software access policies remain distinct: the job role does not itself silently authorize the application.
- **Combined mode:** The hiring manager's single Onboarding approval is final. **Segmented mode:** manager screening is not final; HR/authorized approver makes final approval in **People**. These rules are owned by [Onboarding MASTER](../application_onboarding/MASTER.md); no extra Hire or permission-approval button is introduced.
- **At final approval:** complete the person/hiring transition and commit the already-approved job-role and access-policy assignments through the agreed onboarding workflow. Where the account is provisioned/activated according to the approved authentication flow, those permissions are available **at first permitted login**, with **no second RBAC approval or activation step**. Authentication, account-active state, tenant isolation and business eligibility checks still apply.
- **WHO remains person-first in administration:** People is the single directory and **People → selected person → Roles & access** displays and later manages those approved policies. The technical authorization subject is the verified company login/membership. Resolve the correct Person-to-login relationship without matching by display name or email alone, and fail closed on missing/ambiguous linkage. Do not create a duplicate Users directory.
- **Temporary-access exception:** The separately approved **People "+ Add person" temporary-access invite** in [People MASTER §3A](../people/MASTER.md) is a distinct, currently frozen path for non-hired people. This clarification does not eliminate or unfreeze it.
- **Implementation status is not approval to alter code:** The current RBAC storage links assignments to `member_source + member_id`, not a pre-login Person record, and the Onboarding MASTER lists additional final-approval/login/role implementation gaps. Reconcile those gaps against these approved business rules before proposing migrations or code changes. Do not treat current code behavior as a reason to require the owner to reapprove permissions after login.

**Decision:** Onboarding review defines access; final approval establishes the person's approved job role and software-access policies; first authorized login uses those policies. No separate A/B activation decision.

---

### Owner decision — module administrator access policies and individual tailoring (2026-11-19)

**Approved business design:** “Admin” is not automatically a universal company-wide business-access level. Company access policies may be defined for a specific business area and responsibility, e.g. **Payroll Admin**, **Payroll Clerk**, **Fuel Admin**, **Toll Admin**, **Dispatcher**, and separately **Company Admin**. These examples are **named software access policies**, **not new occupational `person_roles` codes** and not automatic grants from an employment title.

- **Onboarding:** Choose the Person's occupational role(s) as already defined in People/Onboarding, and explicitly assign the appropriate software access policies and permissions **during review, before final approval**. At final approval, the chosen assignments are established as part of the existing Combined/Segmented hiring workflow. First permitted login uses those approved permissions; **no separate RBAC approval**.
- **Policies are reusable starting points:** Payroll Admin may have broad permissions **within Payroll**, while Payroll Clerk may have only permitted tasks, for example View and selected entry functions. Neither title automatically grants access to unrelated Fuel, Dispatch or company settings.
- **Multiple access policies per person:** an authorized administrator may add policies, e.g. **Payroll Admin + Fuel Viewer** or **Payroll Admin + Fuel Admin**, with their normal included permissions. The existing **one primary policy plus additional policies** design remains.
- **Tailoring stays on the selected Person:** under **People → selected person → Roles & access**, the administrator may remove specific inherited permissions for that Person (e.g. Dispatcher cannot view customer Rate Confirmation; Payroll Admin can view Fuel but cannot edit/process Fuel). **This must not modify the shared policy template or other People who hold it.**
- **Personal restrictions override all policy grants** to that Person, including when a second policy would otherwise grant the same function. Backend authorization must enforce the same denial; hiding the button alone is insufficient.
- **Administrative labels are scoped:** **Payroll Admin** means administrator of Payroll functions granted by that specific access policy; **Fuel Admin** means administrator of assigned Fuel functions. Neither means `TENANT_ADMIN`, platform/system authority or permission to grant other people access. **Company Admin** and access-delegation privileges require their own separately reviewed authority and safety rules.
- **Business actions remain explicit**: “Full access” to a module is a reviewed set of its allowed functions, not permission to circumvent payroll finalization, tenant isolation, custody, audit or other business invariants.
- **Current implementation differs:** `stored_policy_decision()` currently gives qualifying tenant admin roles immediate full matrix access and `resolver.py` ignores limits for those roles. This is a **code/design mismatch requiring separate approved migration**; do not treat this documented business rule as an implemented restriction.

**Decision scope:** This confirms department-scoped administrator access policies, explicit multi-policy assignment and per-person restriction of inherited permissions. It does **not** create occupational role codes, prescribe the exact Payroll/Fuel capability catalog, resolve Company Admin privilege delegation or authorize code, schema, policy, deployment or enforcement-flag changes.

---

### Owner clarification — Owner, General Manager and shared access-role templates (2026-11-19)

**Business hierarchy and naming**

- **Company Owner / Owner Admin:** The authenticated company owner has **complete company-operational access** across all business areas and company administration. This is the highest **tenant/company** authority, not the separate platform-system administrator. Authentication, tenant isolation, legal/business validation and audit obligations still apply; “full access” is not permission to violate finalized-record or other domain rules.
- **General Manager (GM) / Company Admin:** A distinct, assignable **software access policy** configured by the Owner on the existing company-wide Roles & Policies page. The Owner chooses exactly which module functions it can view, edit, approve, etc.; **no automatic universal grant** follows from its name. The template can be restricted at creation/edit time and further narrowed for an individual Person. Do not equate GM with the Owner or the technical `TENANT_ADMIN` shortcut.
- **Module managers/admins:** Reusable access-role/policy templates such as **Fuel Admin, Toll Admin, Dispatch Manager, Payroll Admin**, alongside narrower **Dispatcher, Payroll Clerk, Fuel Viewer** etc. An “Admin” suffix means broad permissions **for that module**, not all-company access.

**Two distinct existing UI surfaces — retain and reuse both**

1. **Company-wide Roles & Policies page (existing):** This is where the company **creates, copies, names and edits reusable software access-role templates** and their included business-function permissions. **Reuse and refine the current page rather than build a replacement.** Editing a shared custom template is intended to affect **everyone assigned to that same template**, subject to their own personal limits. This is not the selected-person override editor. Built-in/system-locked templates retain their protection; editing one may require making a company copy.
2. **People → selected Person → Roles & access (existing profile location):** This is where the company **attaches multiple reusable access-role templates to one Person** and makes **person-specific exceptions** by unchecking/removing rights. Those exceptions affect **only that Person** and do not change the shared policy or everyone else assigned to it. Individual explicit restrictions override grants coming from any of that Person's attached policies.

**Illustrative example:** A new dispatcher receives the reusable **Dispatcher** access policy during Onboarding. The company later discovers that dispatchers need an additional driver-related operation; an authorized policy manager updates the **shared Dispatcher template** on the existing Roles & Policies page, and that new permission is inherited by current/future assignees unless personally restricted. One particular dispatcher also receives **Fuel Admin** or another Fuel access policy; the person's Roles & access tab removes Edit/Delete/Process and leaves View, without altering the original Fuel template for other users. A narrower **Fuel Viewer** template can also be assigned when available; the person-level restriction is not a reason to create Dispatcher-1, Dispatcher-2, etc.

**Onboarding integration:** Keep the approved **eight occupational application types/job roles** in [Onboarding MASTER](../application_onboarding/MASTER.md) and [People MASTER](../people/MASTER.md); do **not** silently add Fuel Admin, GM, Payroll Clerk or access-policy names as new `person_roles` codes or separate application types. Instead, the Onboarding review/approval workflow must provide a distinct **access-policy selector** where one or more already-defined company access templates and any specific personal restrictions are chosen. In Combined mode final approval is in Onboarding; in Segmented mode HR's approval is final in People. At that final approval the approved assignments become effective for first permitted login, with no secondary RBAC approval.

**Implementation/verification boundary:** The existing policy API and custom policy-cell update code (`app/routers/rbac_admin.py`, `app/services/rbac_admin_service.py`) support shared template editing, and member assignments reference `policy_id`. **Do not claim the entire target end-to-end flow is already wired**: the People profile, Onboarding access selector, person/account mapping, real route enforcement, catalogue expansion, and policy edit propagation tests need investigation and separate authorization. Source `stored_policy_decision` currently grants legacy tenant admins full access regardless of member limits; this must be reconciled with the agreed distinction between Owner, GM and module managers.

**Settled:** A GM/Company Admin is configurable and individually restrictable like other non-owner access-policy holders. **Still open:** The exact delegation/recovery controls for who may edit shared templates or another person's access; do not infer this privilege merely from the GM label.

---

### Owner decision — Owner-controlled role builder and comprehensive permission catalog (2026-11-19)

**This supersedes speculative predefined privilege lists for GM, Payroll Admin, Dispatcher, Fuel Admin and other access-role names. The company Owner decides each policy's actual permissions.**

- **Owner Admin / company owner is the master:** Complete company-operational and administrative access, within authentication, tenant, legal/business invariants and audit controls. The Owner uses the **already-existing Roles & Policies page** as the main company-wide **access-role builder**. The page is to be **refined/reworked, not replaced**.
- **Build any reusable software access role:** The Owner names a role such as Company Admin (GM), Dispatcher, Fuel Admin, Toll Admin, Payroll Admin or Clerk, and **selects its functions from across all modules**. Role names impose no fixed bundle of rights. A Dispatcher access role could include Load Edit/Assign, Fuel View and Tolls View. The Owner can return and change the *shared role template*; those changes affect all persons assigned that template, **except where an individual's explicit restrictions block a permission**. Shared policy edits must be audited.
- **Three-layer role editor:** (1) **Module** organization (Fuel, Tolls, Dispatch, Loads, Payroll, ELD, People, etc.); (2) **Business functions** a role may use (View, Create, Edit, Import, Assign, Approve, Process, Download, etc., with module-specific meanings); (3) **Scope/sensitive data** (All/Assigned/Own where real relationships are supported, and protected fields such as customer rates). The module category is a navigational grouping; no independent mandatory `module.open` grant is implied.
- **Build the catalog from real APIs, but not one checkbox per endpoint:** Use the **registered production method/path inventory (~426 in the November 19 report, subject to revision reconciliation)** as evidence of actual operations. Explicitly classify *every* route, then group those endpoints into clear, human-understandable **business permissions** with auditable route-to-permission mappings. One function may protect several routes; one route can require more than one permission or additional record/field checks. Public/authentication, applicant-token, platform and developer-tool security paths are classified but **not turned into user-selectable company business permissions**. Never expose raw route URLs as the role editor's primary vocabulary.
- **Individual assignment and tailoring:** During Onboarding review, assign one or more company-defined software access policies to the applicant; no new occupational application types are needed just to add software access. At the existing final approval, the person, approved job roles and software policy assignments are established for first permitted login. Afterwards, **People → selected person → Roles & access** is the person-specific assignment and restriction editor; an individual may have multiple templates but unchecking specific inherited functions restricts **only that Person**, not the global template.
- **No redundant role variants:** A needed function for *all* Dispatchers belongs in the shared Dispatcher template. A special restriction for *one* Dispatcher belongs in their People access profile. Backend effective rights must reconcile policy grants and person-level denials correctly regardless of how many policies are assigned.
- **GM decision A clarified:** Company Admin / GM is a company-defined policy, potentially broad but **not automatically identical to Owner**. The Owner may choose restricted Payroll, Fuel, Dispatch or other rights in the shared GM template and may apply individual restrictions to the GM in People. Module managers and clerks are equally configurable. Do not ask the Owner to stipulate fixed module grants for every role before building the catalog.
- **Not yet wired:** The policy template management API is present, but the complete business-action catalog, its exact route mapping, refined page, Onboarding selection, People linkage and fully active Casbin enforcement are not confirmed implemented. Preserve existing protections until owner-authorized migration and tests. `stored_policy_decision` presently short-circuits certain legacy admin roles and their personal limits, which conflicts with restrictable GM if mapped to those technical roles. Track remediation in [TODO.md](TODO.md) rather than silently changing code.

**Next work:** Inventory/verify the present Roles & Policies screen, produce the complete route-to-business-permission catalog with module/function/scope labels, and design its integration into **that existing screen**; do not write a new role editor or implement permission enforcement without further approval.

---

### Owner decision — Demo-defined starter roles seeded at tenant provisioning (2026-11-19)

**Approved target:** TruckERP is shipped with a **predefined library of business access-role templates and their permissions**. During **demo configuration**, the Owner and development team will use the existing Roles & Policies page and the complete business-function catalog to agree the initial standard role names and permission sets. **Do not hard-code guessed permissions for these roles now**: demo choices will define the approved baseline.

- **At new-tenant provisioning:** Automatically provision the approved baseline access-role templates **and their selected permission cells** into **that new tenant's own RBAC policy storage**, so every company starts ready to assign them during Onboarding without manually recreating roles. Provisioning is tenant-isolated and idempotent; it must not overwrite a tenant's later customizations on retry.
- **Editable per tenant:** The company Owner can customize any supplied role's permissions, rename/configure it as allowed by the policy design, create more roles, or copy an existing role. Those changes are **local to that company**, never reflected in other tenants or the central starter definitions. Changes to a shared role within one tenant update its effective permissions for all people assigned that tenant role, except individual restrictions.
- **Preserve a controlled product baseline:** The product's approved default templates should be versioned separately from tenant-customized policies, so future deployments or product upgrades cannot silently reset a company's edits. Distinguish **global provisioned baseline**, **tenant-editable working role**, and **Owner's protected access/recovery authority**. Exactly how the current `kind=system` locked template behavior transitions to editable tenant copies is an implementation-design task, not permission to unlock or rewrite existing system rows.
- **Across all modules:** The starter roles are built from the same three-layer catalog **module → function → scope/protected fields** used for custom roles. This includes cross-module grants where appropriate; the Owner can change a default Dispatcher role's Fuel rights or add newly classified actions later.
- **Assignment:** Existing Combined/Segmented Onboarding final approval selects and assigns those tenant-local predefined/custom roles to the Person; People → selected Person → Roles & access can add other roles and apply individual denies. No extra login or RBAC approval is required.
- **Implementation gap:** Existing `seed_system_policies` / `seed_system_policies_async` create starter `kind=system` policies; `rbac_admin_service._policy_locked` treats `kind=system` as locked. A custom policy can presently be created by copying a source policy. These are useful building blocks but **do not yet establish automatic, editable demo-approved policy provisioning**. Verify the actual tenant provisioner and migration/backfill path before changes.

**Owner's rule:** Define the defaults once in the demo, provision them to every new tenant, and let each tenant adjust its own roles and permissions without affecting anyone else. Retain Owner Admin's complete company authority; do not treat editable GM/Company Admin role templates as the protected Owner account.

---

## Owner decision — tenant-editable provisioned roles (2026-11-19; supersedes locked tenant starter roles)

**Approved target architecture:** The demo defines and approves the product's standard access roles and business-function permissions. Tenant provisioning installs independent, editable tenant-owned copies of those defaults. Each company Owner may edit, rename, add, remove, or replace its own role definitions and permissions, and create new roles, using the existing Roles & Policies page. Changes to a company's shared role affect its assigned people subject to their individual restrictions, and never change any other tenant or the product's source templates.

**Superseded behavior:** Provisioned tenant role definitions must **not remain immutable merely because they came from a system starter template**. Retire/replace the old tenant-side `kind=system` editing lock and legacy seeding behavior as part of the new authorization architecture, rather than preserving it as the final tenant permission rule. Do not delete the central versioned product template library: it is a source for provisioning, not an authority to overwrite tenant-owned edits.

**Authority separation:** Owner Admin retains complete company-operational authority and protected recovery controls. The Owner can define a GM / Company Admin role with any chosen grants or restrictions; its title does not create Owner privileges. Tenant isolation, authenticated identity, delegated grant authority, backend deny enforcement and business-state controls still apply.

**Implementation guardrails:** This is an approved **design decision**, not a claim that current code has been migrated. Inventory existing `kind=system` references and seeding/upsert paths; design safe migration for existing tenants; ensure provisioning retries and upgrades do not overwrite customizations; test editing, individual overrides, isolation, and Owner recovery. No runtime code or schema changes are approved by this documentation update.

---

### Owner decision — permissions for universal Payroll deduction disputes (2026-11-21; design only)

- The same authorization model applies to disputed **deductions and charges from any source**, not only Fuel: Tolls, HR-managed deductions and agreements, Fuel, and other current or future source modules/expense types.
- Authorized Payroll users may **open a dispute** on a deduction or charge. The appropriate source-module administrator (e.g. Fuel Admin, Tolls Admin, HR Admin) has authority to **correct the underlying source record** within that module's normal rules. The corrected information returns to Payroll for processing.
- The company owner may **explicitly grant Payroll users direct correction permission** for an individual source module. This does not grant unrestricted access to every module; source-specific editing is governed by that source's RBAC permission and audit/validation path. Such permission is optional and never implied merely by Payroll access.
- Dispute creation and source-data correction are distinct permissions. Define the final action/resource catalog and detailed approval/hold permissions when the Payroll workflow is built; **do not hardcode Fuel-only permission logic** or pre-assign a blanket edit right to Payroll.
- Payroll owns the dispute workflow (Payroll MASTER); each source module retains ownership of its records. **Design/documentation only**; no claim that the permissions, UI or processing is implemented.

---

## 4. Casbin shape

Request: **who** (`sub`), **company** (`dom` = tenant id), **what** (`obj` = data area / field), **action** (`act`) → allow / deny.

| | Today (V1, built) | Target (to design with the owner) |
|---|---|---|
| Who | Workspace role (`OWNER`, `ADMIN`, `TENANT_ADMIN`, `TENANT_OWNER`, `TENANT_MEMBER`) | The person, grouped into policies (base + add-ons) |
| Effect | Allow only | Allow + deny; deny wins |
| Storage | Files: `app/authz/casbin/model.conf`, `policy.csv`, `policy_prospective.csv` | Company-editable policies (stored per tenant) |
| Per person | None | Add-ons and taken-away list |

**Permission-bearing operation order:** 1) authenticated identity/session and tenant context, 2) applicable subscription/HTTP security checks, 3) **Casbin user authorization** (object/action/own-record or field scope), 4) independent module business rules (state, custody, concurrency, documents). Tenant security and business rules are not delegated to Casbin. Login, health and genuine public/technical HTTP endpoints follow their documented security checks and need not invent a user-permission decision; every route still appears in the HTTP/security inventory.

---

## 5. What is built (Casbin)

- `casbin==1.41.0`; model + policy files; capability catalog; shadow comparison; simulated decision matrix.
- **The V1 decision report is test output, not rules.** `app/authz/matrix.py` renders it and `tests/test_authz_matrix.py` writes it to a temp file; it is no longer stored in the repo (`DECISION_REPORT.md` removed 2026-11-19). It is a role-only simulation: do not read it as policy. **This MASTER wins.**
- Admin roles keep the access they have today.
- **One switch: `CASBIN_ENFORCEMENT`** (default **off**; row 16, replaces `CASBIN_LOAD_PILOT_ENFORCEMENT`, `CASBIN_DISPATCH_PILOT_ENFORCEMENT` and `RBAC_POLICY_ENFORCEMENT`). Gated routes: Loads view (`GET /api/v1/loads`, `GET /api/v1/loads/{id}`), create, update; trip create, trip assignment, trip schedule / movement plan, future movement plans.
- When on, Casbin decides every gated request: the member's stored Access Policies first (company DB tables, `casbin_stored.py`); if none apply (not installed in the company, nothing attached) the shipped role defaults in `policy_prospective.csv` decide. Admin roles keep full access. A missing or invalid policy returns 403 `AUTHZ_UNAVAILABLE` (fail closed).
- **Route gate (rows 19/20):** `app/authz/route_gate.py` attaches one Casbin gate to every route that has a binding in `app/authz/routes.py` (`attach_route_gate(app)` at the end of `main.py`). Switch off: no-op. Switch on: stored Access Policies, then the *enforced* role defaults (`load_enforced_policy`, generated from the catalog: today's admin-only contracts stay admin-only; everything else follows the prospective grants). The old per-route checks (`is_tenant_admin`, `require_fuel_capability`) still run after the gate and are removed only after the switch is on and proven.
- **Rollback:** set the switch to false and restart the API. Nothing in the database to roll back.

---

## 6. Not decided yet (discuss when merging the two designs)

- **Field-level hiding per person (future, owner 2026-11-16):** when a role is given, choose which fields that person cannot see (e.g. a temporary dispatcher sees less than a company dispatcher). Until then, temporary-access invites use only Read and write / Read only (People MASTER §3A).

- The full list of data areas, fields and actions, and the built-in policies.
- How policies are stored and edited per company.
- "Own records only" conditions beyond drivers.
- The People access screen (account, access, their record tabs) on Casbin.
- External access-only users (contractor, programmer, auditor).
