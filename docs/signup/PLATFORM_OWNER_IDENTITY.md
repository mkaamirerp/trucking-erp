# Platform owner identity (checkpoint 2)

## Tables (platform DB `trucking_erp` only)

- **`platform_owner_profiles`** — one row per owner email (`email_normalized` unique). Name, email, phone, `email_verified_at`. **No password, session, or subscription.**
- **`platform_tenants.owner_profile_id`** — FK to owner profile (`ON DELETE RESTRICT`). Nullable for legacy tenants until backfill or rebuild.

## Behavior (this checkpoint)

- **New workspaces** (`provision_new_workspace_for_platform_user`): upsert owner profile from creator fields; set `tenant.owner_profile_id`.
- **Intake / signup owner gate**: owned workspaces = tenants linked by `owner_profile_id` **or** legacy `tenant_memberships.is_break_glass_owner` (demo until backfill).

## Not in this checkpoint

- Passwords still on `platform_users` at signup; `tenant_auth_mode` unchanged.
- No backfill of demo owner profiles (optional later).
- Regulatory company fields still on `platform_company_profiles` (move to tenant DB is a later checkpoint).
