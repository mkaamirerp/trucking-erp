# Casbin prospective permission inventory

> **Status: reference inventory only — NOT the active authorization policy.** This file records what is currently listed in the proposed Casbin CSV. It is not approval to enable enforcement, change access, or update any endpoint. The authoritative RBAC design document remains [`MASTER.md`](MASTER.md).

## Source and scope

- **Repository:** `mkaamirerp/trucking-erp`, branch `people-slice-1`.
- **Source:** [`app/authz/casbin/policy_prospective.csv`](../../app/authz/casbin/policy_prospective.csv), source blob SHA `bcea6bc8293c22d55d2572ad11b43dba4430d89e`.
- **Scope:** distinct Casbin `(object, action)` entries and listed role subjects; **not** a route-to-permission mapping or live access audit.
- **Snapshot:** 37 objects, 301 policy rows, 6 subject names, 63 distinct object/action pairs.
- **Policy facts:** effects = `allow`; policy domains = `*`. The `*` domain does not itself establish tenant isolation; the application must validate tenant context before evaluation.
- **Enforcement:** this prospective file is used by the disabled-by-default Loads/Dispatch pilot paths in `app/authz/enforce.py` when enabled; it is not the regular shipped `policy.csv`. These rows must not be presented as the permissions users currently have.

## Reading the access tiers

| Label | Policy subjects granted that action |
|---|---|
| **Admin** | `OWNER`, `ADMIN`, `TENANT_ADMIN`, `TENANT_OWNER` |
| **Ops** | Admin subjects **plus** `OPERATIONAL_FULL_ACCESS` |
| **Member** | Ops subjects **plus** `TENANT_MEMBER` |

These tier labels are **only shorthand for the exact role rows in the CSV**. They do not imply role inheritance, employee job roles, a user's actual role assignment, or an effective permission today. `TENANT_MEMBER` is a role subject, not a per-person rule.

## Prospective object/action inventory

Every table below is derived from the CSV. An action not listed for an object has **no grant in this prospective file**; that is not proof the production API denies the action.

### Tenant / company administration (6 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `tenant.admin` | `access` (**Admin**) |
| `tenant.full_access` | `access` (**Admin**) |
| `tenant.users` | `list` (**Member**); `invite` (**Admin**); `suspend` (**Admin**); `reactivate` (**Admin**); `resend_invite` (**Admin**); `remove` (**Admin**); `unlock_sign_in` (**Admin**); `update_access_level` (**Admin**) |
| `tenant.signin_security` | `view` (**Member**) |
| `tenant.company` | `view` (**Admin**); `manage` (**Admin**) |
| `tenant.broker_intake` | `view` (**Admin**); `manage` (**Admin**) |

### Fuel (3 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `fuel.providers` | `view` (**Admin**); `manage` (**Admin**); `test_connection` (**Admin**); `sync` (**Admin**) |
| `fuel.review` | `view` (**Admin**); `manage` (**Admin**) |
| `fuel.reconciliation` | `view` (**Admin**); `run` (**Admin**) |

### Loads (4 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `loads.records` | `view` (**Member**); `create` (**Ops**); `update` (**Ops**); `mark_ready` (**Ops**); `cancel` (**Ops**) |
| `loads.documents` | `parse` (**Ops**); `confirm` (**Ops**) |
| `loads.custody` | `view` (**Member**) |
| `loads.notes` | `view` (**Member**); `create` (**Ops**) |

### Trips (6 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `trips.records` | `view` (**Member**); `create` (**Ops**); `cancel` (**Ops**); `complete` (**Ops**) |
| `trips.membership` | `manage` (**Ops**) |
| `trips.assignment` | `manage` (**Ops**) |
| `trips.schedule` | `manage` (**Ops**) |
| `trips.execution` | `signal` (**Ops**) |
| `trips.custody` | `transition` (**Ops**) |

### Dispatch (1 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `dispatch.board` | `view` (**Member**) |

### Tolls (4 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `tolls.records` | `view` (**Member**) |
| `tolls.imports` | `manage` (**Ops**) |
| `tolls.review` | `manage` (**Ops**) |
| `tolls.manual` | `manage` (**Ops**) |

### People (6 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `people.directory` | `manage` (**Ops**) |
| `people.drivers` | `manage` (**Ops**) |
| `people.driver_profile` | `manage` (**Ops**) |
| `people.driver_documents` | `manage` (**Ops**) |
| `people.compensation` | `manage` (**Admin**) |
| `people.role_configuration` | `manage` (**Admin**) |

### Payroll (4 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `payroll.periods` | `open_close` (**Admin**); `update` (**Ops**) |
| `payroll.profiles` | `manage` (**Ops**) |
| `payroll.entries` | `manage` (**Ops**) |
| `payroll.runs` | `manage` (**Admin**) |

### Assets / fleet (3 objects)

| Casbin object | Action → subjects granted |
|---|---|
| `assets.trucks` | `view` (**Member**); `manage` (**Ops**) |
| `assets.trailers` | `view` (**Member**); `manage` (**Ops**) |
| `assets.fleet` | `view` (**Member**) |

## Observations requiring owner review — not design decisions

1. **Role-only rather than person-specific.** Policies have workspace-role subjects, no person-specific grants, no add-on policies, and no `deny` rows. They cannot express the approved concept of an individual Dispatcher whose Fuel access or Rate Confirmation editing is removed. The Casbin model supports a deny effect, but this CSV contains none.
2. **Several potentially broad prospective reads.** `TENANT_MEMBER` is granted `tenant.users:list` and `tenant.signin_security:view`, along with selected Loads, Trips, Dispatch, Tolls, and Assets views. These grants require deliberate review of what data the related operations expose; their mere presence is not proof of a current leak.
3. **Sensitive writes and coarse actions.** `people.directory:manage` and the `people.drivers` objects are granted to Ops; `payroll.profiles:manage` and `payroll.entries:manage` are also Ops, whereas `people.compensation:manage` and `payroll.runs:manage` are Admin only. `manage` is too broad to infer separate read/create/edit/export privileges.
4. **Critical action distinctions must not be collapsed.** `loads.notes:view` = Member, but `loads.notes:create` = Ops. `payroll.periods:update` = Ops, while `payroll.periods:open_close` = Admin. `tenant.users:list` = Member, while user administration actions are Admin.
5. **People scope is dated.** `people.drivers`, `people.driver_profile`, and `people.driver_documents` are driver-centric object names. This should be compared with the unified People Directory model, without changing a working route or renaming objects based solely on this inventory.
6. **Granularity is incomplete.** Many objects use `manage`, and the CSV does not capture the requested individual Read, Create, Edit, Delete, Print, Export and other rights for each business record type. No separate record-ownership predicates, sensitive-field rules, or per-person exception entries are present.
7. **Catalog gaps.** No objects exist here for accounting/invoicing, safety, maintenance, general document access, compliance, reporting, or driver mobile operations. **Missing from this CSV does not mean a feature or route is currently unprotected**; route inventory and runtime checks are needed to establish real coverage.
8. **Tenant boundaries must be verified separately.** All prospective rows have `dom=*`; the matcher permits that wildcard. The application's authenticated tenant boundary must be established outside these rows. A future tenant-editable policy cannot be assumed tenant-scoped simply because Casbin has a `dom` field.

## Non-goals and next evidence required

- This is **not** `CASBIN_ROUTES`: it has no HTTP methods, endpoint paths, dependencies, or account-specific outcomes.
- Do not infer that 37 objects cover 428 routes, or that an object has a live consumer.
- Do not edit `policy_prospective.csv`, `policy.csv`, `model.conf`, enforcement flags, role mappings, or the Roles UI from this document.
- Keep the independent **route-by-route inventory** separate: module, method/path, active authorization function, who passes, object/action mapping, tenant/record restrictions, and enforcement status.
- If the prospective policy changes, regenerate/check this snapshot against the actual CSV and flag differences rather than treating this Markdown file as executable policy.

---

*Reference snapshot produced from the read-only source file; no security implementation changes are implied.*
