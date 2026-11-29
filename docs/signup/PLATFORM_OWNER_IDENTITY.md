# Platform owner identity and three layers

## Three layers (product model)

| Layer | Isolation | Where it lives |
|-------|-----------|----------------|
| **Platform** | Its own world. Only platform admins (+ future platform console) on apex. | `trucking_erp` DB |
| **Owner** | Not isolated across companies. One owner profile per email; many companies via `owner_profile_id`. | `platform_owner_profiles` → `platform_tenants.owner_profile_id` |
| **Companies** | Fully isolated. No company sees another’s people, data, or logins. | One PostgreSQL DB per company (`tenant_<slug>`) |

Intake/signup **email and phone checks** hit the **owner layer only** (not tenant `tenant_users`, not “any `platform_users`”).

**Login and passwords are per company:** each company has its own `tenant_users` row (and `password_hash`) in that company’s DB. Changing password in company A does not change company B. One password across all owned companies would be a **separate product decision** (not implemented).

## Tables (platform DB)

- **`platform_owner_profiles`** — one row per owner email (`email_normalized` unique). Name, email, phone, `email_verified_at`. **No password, session, or subscription.**
- **`platform_tenants.owner_profile_id`** — FK to owner profile (`ON DELETE RESTRICT`).

## Implemented checkpoints

### Owner gate (intake / signup)

- Owned workspace detection: `owner_profile_id` and legacy break-glass (until legacy data is gone).
- Public check returns **outcome only** (no tenant names or slugs).

### New workspaces

- Upsert owner profile; set `tenant.owner_profile_id`.
- `tenant_auth_mode = tenant`.
- Creator password on **`tenant_users` only**; clear **`platform_users.password_hash`** only when this signup **created** the platform row (do not mutate an existing employee’s platform row).
- OTP cookies: JWT `sub` = `tenant_users.id`.

### Slug-only company login (checkpoint 4)

- **`POST /api/v1/auth/login`** without workspace host context (**apex / marketing host**) returns **400** with guidance to use `https://<slug>.<base_domain>/login`.
- Company operators must sign in on their workspace host, not `truckerp.me`.

## Still pending (checkpoint B and later)

- Remove or narrow **`platform_users`** stub for owners; tenant-only invites.
- Dedicated **platform admin** login (standalone `platform_admins`, no company login on apex).
- Move regulatory company fields to **tenant DB**.
- Turnstile on intake; reduce email enumeration on check-email.
