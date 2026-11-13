# Legacy platform_company_profiles dropped (owner: "1") — 2026-11-13, branch people-slice-1
Commit: see `git log -1` on people-slice-1.
- Backup first: backups/pre_drop_pcp_<UTC>/trucking_erp.dump (pg_dump -Fc; not committed). Table held 1 row (demo, an old mirror copy; same values live in tenant_demo.company_profile).
- New platform revision 0048_drop_platform_company_profiles (downgrade recreates the empty table; downgrade NOT exercised). Applied on api start: alembic_version = 0048, to_regclass(table) = NULL.
- Removed: PlatformCompanyProfile model/export; W9 block of tools/migrate_local_storage_to_s3.py (keys are in company DBs now); company-profile insert in tests/support/rbac_proof_bootstrap.py; legacy-table asserts in signup tests.
- Verified: signup, owner-sync, load-parser, identity, isolation, invite, schema tests 108 passed (test DB migrates to 0048); live: api healthy, demo prefill still served from tenant DB, no errors in api log. api rebuilt, image prune, df 11G.
- Docs: COMPANY_PROFILE_MOVE_PLAN §11, TODO updated.
- Not done: step 4 (owner name/phone/email still duplicated in platform_users); full-suite baseline; browser check.
Decisions: 1) Do step 4 now?
