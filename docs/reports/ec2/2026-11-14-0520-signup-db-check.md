# Read-only DB check after on-screen signup (SELECT only, read-only session; no code/config changes)

- Platform DB trucking_erp: platform_tenants=1, platform_owner_profiles=1.
- Tenant: id 566, slug `demo`, "11036696 Canada Inc", ACTIVE, db tenant_demo READY, created 2026-11-14 05:08:04Z; owner email mkaamir@gmail.com.
- platform_otp_tokens: 1 row total (purpose signup_email_verify, email mkaamir@gmail.com): consumed_at set 05:08:04Z, superseded_at null, failed_attempts 0. Columns are consumed_at/superseded_at (no "used").
- Old signup tables: signup_otp_tokens=0, platform_workspace_claims=0, platform_onboarding_payloads=0, platform_workspace_intake_requests=0.
- signup_attempts=1 (NOT empty): state PROVISIONED, created 2026-01-31, so older than today's test. onboarding_token_lookup=52.
- Owner profile (platform): phone +16472419696 and address 592 FLORENCEDALE CRES, kitchener, ON, N2R 0N4, CA are stored there too.
- tenant_demo people (1 row, email mkaamir@gmail.com): mobile_phone +16472419696, work_phone +16472419696, phone empty; address 592 FLORENCEDALE CRES, kitchener, ON, N2R 0N4, CA.
- tenant_demo company_profile: 1 row (address same as above, company_phone empty).
- No password hashes or secrets were selected or printed.
- Verified: queries via docker exec psql with default_transaction_read_only=on; disk 9.3 GB free.
- Not done: no tests run; owner profile still holds phone/address on the platform side.

Decisions: 1. Owner phone/address are duplicated in platform_owner_profiles; intended? 2. signup_attempts (1 row) and onboarding_token_lookup (52) are not empty; drop or keep?
