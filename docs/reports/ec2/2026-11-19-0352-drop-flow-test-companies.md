# Dropped the 7 throwaway "Flow Check" companies (owner approved, PIN given by owner in chat)

- Branch `people-slice-1`; docs-only commit; no code changed.
- Ran `tools/reset_signup.sh` once per company, PIN as an environment variable only (not saved anywhere): flowb1439e9b, flowfd882e82, flow0d75847c, flowa0e2ff01, flow541a9612, flow3a5c30b2, flow062b7da0. Each: database dropped, platform rows, owner login and files removed, registry slug removed.
- Verified after: only `tenant_demo` and `trucking_erp` remain (plus the invalid leftover `tmp_check_a87a8da45bbbe43d`); `platform_tenants` has only demo (566); tenant_demo still at `pp01a`; demo signed-in check 200; API healthy.
- Settles the "migrate other companies to pp23a/pp01a" question: no other company exists.
- Not done: `tmp_check_a87a8da45bbbe43d` (invalid database, not covered by the script) still exists; the PIN was typed in chat, so the owner may want to change it.
- Decisions: 1. Drop `tmp_check_a87a8da45bbbe43d` with `DROP DATABASE ... WITH (FORCE)`? 2. Next row?
