# Test failure groups (read-only analysis, no tests run)

Source: clean-checkout HEAD full run `full_head.txt` (276 failed, 188 errors, 2000 passed, 71 skipped).
Counts below = distinct failing/erroring tests with a captured traceback (230); summary-line totals are higher
because setup+teardown errors and parametrized cases repeat. "Mine" run (274F/187E) differs by only a few
auth/identity tests, so groups are the same. Causes are read from tracebacks only; nothing was reproduced.

| # | Count | Examples | Cause | Verdict |
|---|-------|----------|-------|---------|
| 1 | 35 | TestLoadAuditEvents.test_create_and_update_writes_audit_events; TestLoadCancelIssue5.test_physical_delete_still_blocked | Tests POST loads with a load_number; API now returns 400 "load_number is assigned automatically" | STALE TEST (feature moved) |
| 2 | 32 | TestTripAssignmentIssue16.test_overlap_same_driver_blocked; test_ltl_four_plus_six_two_plans_one_trip_each | Driver create now needs body.person_id (422); old fixtures pass first/last_name; Driver/TenantUser reject last_name/first_name kwargs | STALE TEST (people-SoT refactor) |
| 3 | 29 | test_non_admin_forbidden_on_all_routes; test_flag_on_cross_tenant_forbidden (test_rbac_admin_api.py) | Test guard fails: "RBAC admin API tests must not use TEST_BYPASS_AUTH" | ENVIRONMENT/SETUP (test env sets TEST_BYPASS_AUTH) |
| 4 | 26 | TestCustodyOperationalSlice2.test_acme_flow; test_gmail_delta_sync_upsert_is_idempotent | Integration isolation guard refuses tenant slug 'demo'/random slugs; "Tenant inactive or not found"; 3 teardown IntegrityErrors; payees table missing | ENVIRONMENT/SETUP (disposable DB/tenant config) |
| 5 | 17 | test_applicant_file_exploit_is_blocked_and_owned_downloads_work; TestPeopleWorkspaceDriverRoleConfiguration.test_patch_creates_row | 403 "<feature> is not available for this workspace (no subscription)" (admin tools, onboarding, payroll, people docs) | STALE TEST (new subscription gate; fixtures lack entitlement) |
| 6 | 31 | TestTripCreateStatusGuard.test_omit_status_planned (403); test_unlock_login_clears_streak_and_tenant_email_rate_limits; test_smoke_wrong_password_not_turnstile_on_first_attempts (403!=401) | Mostly 403 from the same host/tenant gates as 3-5 (smoke login tests hit the isolation guard); StopIteration/anyio loop errors in login tests | ENVIRONMENT/SETUP (mixed; spot-checked, not all traced) |
| 7 | 13 | test_returns_sparse_shape_when_no_openai_client_or_key; test_generate_no_payee_owner_operator_gets_owner_operator_payee | Fakes out of date: db.execute mock returns coroutine (load_parser_duplicate_precheck.py:75), _FakeSession has no scalars, SimpleNamespace lacks employee_number/tax_id_encrypted | STALE TEST (code changed under mocks) |
| 8 | 5 | test_exactly_one_head_and_it_is_the_pin; test_settings_pin_is_the_head | Alembic head is cp01_company_profile; tests pin f03_custody_corrections_x5 | STALE TEST (pin not bumped) |
| 9 | 3 | test_ssm_check_missing_jwt_secret_fails; test_diff_does_not_touch_email_intake_or_the_original_parser | scripts/start_api_with_ssm.sh absent in container; `git diff` exits 128 (no git repo in container) | ENVIRONMENT/SETUP |
| 10 | 3 | test_s3_purge_applicant_docs_prefix; test_s3_purge_uses_trailing_slash_prefix_and_deletes_only_listed_keys (assert 0 == 2) | S3 purge deletes nothing under mocks; not traced | STALE TEST (probable; unverified) |
| 11 | 3 | test_unmapped_routes_are_explicit_and_new_writes_fail (test_authz_route_inventory.py:201); test_pilot_is_only_on_the_four_load_routes | Route inventory lacks newer writes (movement-plan PUT, rbac seed/policies, people reactivate) | STALE TEST (allowlist not updated) |
| 12 | 9 | test_http_switch_on_allows_admin_pilot_routes[OWNER] (test_authz_phase4b.py:189); test_http_load_integrity_guards_still_apply[True] (:355) | HTTP calls with stubbed services return 500 instead of 200/201/409; server-side cause not captured in output | POSSIBLE REAL BUG (root cause unknown) |
| 13 | 1 | test_driver_list_out_keeps_driver_row_when_unlinked | app/schemas/driver.py:277 DriverOut.model_validate raises "phone_number is required" for an unlinked driver; test expects the row kept | POSSIBLE REAL BUG |
| 14 | 1 | TestGetTripDetailService.test_trip_not_found | asyncpg DataError: id 9999999999 out of int32 range; service does not guard oversized trip_id | POSSIBLE REAL BUG (or bad test id) |
| 15 | ~23 | test_resolve_person_never_merges_by_email (NameError person_b); test_backfill_encrypts_legacy_plaintext; test_forced_login_step_up_full_flow | Long tail of single failures (PII key missing, test NameError, TenantAuditLog dual-write gone, platform-mode login removed by 0ad6aa8) | MIXED: mostly STALE TEST / ENVIRONMENT; per-test triage not done |
