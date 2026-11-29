# Fix the 10 baseline-failing tests (parser + authz matrix)

- Branch `people-slice-1`; commit: see `git log -1`. Test and generated-file changes only; no app code.
- `test_load_document_parse_guarded.py` (9 tests): db argument was a bare `AsyncMock`, so the duplicate pre-check got a coroutine instead of a result; added `_empty_db()` double (no prior load found).
- 2 tests in that file were stale: skipped warning text is now "Semantic LLM not configured..."; default client now goes through `load_document_parse_semantic_llm.openai_chat_json_schema_content` (provider pinned to openai in the test).
- `app/authz/DECISION_REPORT.md` regenerated with `write_decision_report()` (it was stale: payroll/driver_roster rows from earlier rows, plus load_lab removal). Generated file, no logic change.
- Verified: guarded + golden 18 passed, 1 skipped; `test_authz_matrix.py` 9 passed; openai_chat_json_schema + reset_signup tests pass. Throwaway DB only.
- Not done: removing `DECISION_REPORT.md` from the repo (separate TODO item awaiting your OK); not deployed.
