# User hub — “Link to person” (proposal, not implemented)

Phase 1 ships the **Their record** tab read-only. The mockup’s **Link to person** control is disabled pending owner approval because it writes into **People** / **tenant_users** (shared module, AGENTS.md STOP).

## Intended behavior (product)

1. Admin picks an existing **Person** row from the tenant directory (search by name; no email auto-match for login linking).
2. System records the association between the workspace member and that person:
   - **Platform auth:** set `people.platform_user_id` to the member’s `platform_users.id` (only when currently null, or with explicit relink audit).
   - **Tenant auth:** set `tenant_users.person_id` for the mapped `tenant_users` row (via `tenant_workspace_members.tenant_user_id`).
3. No field copy from login into People; the person row remains authoritative for HR data.

## Files / writers likely touched (after approval)

| Surface | Change |
|--------|--------|
| New approved API (likely under existing `rbac_admin` or `people` router) | `POST .../members/{source}/{id}/link-person` with `{ person_id }` |
| `app/services/people_workspace.py` or tenant provisioning helpers | Atomic update + audit |
| `people.platform_user_id` / `tenant_users.person_id` | Single-writer updates with tenant isolation |
| Audit | `audit_events` module `people` or `rbac`, action `member_person_linked` |

## Risks

- **Wrong person selected:** operational and payroll data would show under the wrong login until corrected (needs relink + audit, not silent overwrite).
- **Duplicate links:** one platform user must not map to two people; unique index on `(tenant_id, platform_user_id)` where not null must be respected.
- **Tenant vs platform auth:** dual-write workspaces need the same link on both sides if maps exist.
- **RBAC bypass members:** linking does not change admin bypass; effective access unchanged.

## Tests (when approved)

- Disposable DB: link sets `how` path, idempotent relink rejected, cross-tenant person rejected, audit row written.
- UI: enable button, picker, success state on Their record tab.

**Status:** waiting for owner approval before any write path or enabled UI.
