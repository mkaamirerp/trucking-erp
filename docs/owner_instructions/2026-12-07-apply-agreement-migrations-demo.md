# 2026-12-07 — Apply the agreement migrations on Demo and run a simple terminal test (saved verbatim)

Task: apply the agreement migrations on Demo and run a simple terminal test that existing links still work.
Do not build anything new. Do not change code unless a test fails; if one fails, stop and report.
No database backup or data dump.

1. Migrate and deploy
   - Run tenant migration ag01_agreement_tables on tenant_demo and platform migration pf02_tax_form_templates.
   - Rebuild and restart with main (0dcc39c7 or later), following the AGENTS.md deploy and rollback-image rule.
     Confirm the api container is healthy.

2. Terminal tests (real Demo admin session, curl against demo.truckerp.me, real database)
   a. Tables exist: compensation_agreements, agreement_signatures, payee_bank_accounts,
      person_tax_claims (tenant_demo) and platform_tax_form_templates (platform).
      The application_access_tokens row count is the same as before the migration.
   b. Create a new DRIVER invite. The link opens (200).
   c. Save a draft through that link, reopen it, and confirm the draft is still there.
   d. Submit the application. The same link now refuses (410), and the applicant sees the closed message.
   e. Request documents on a submitted application. The document link opens and accepts one upload.
   f. Open an invite link created BEFORE the migration (an unused draft invite on Demo). It still opens.
   g. Inside a transaction that is rolled back, try three bad inserts and confirm the database refuses each:
      - a token with purpose 'agreement' and no agreement_id
      - an invite token with no application_id
      - an update to terms_snapshot on an agreement row that already has one
   h. Open Onboarding and People in the browser. Both load with no errors in the API logs.

3. Final report, short:
   - migration result
   - a table of tests a–h with expected / actual / PASS or FAIL
   - IDs of any test data left on Demo
   - df -h /
   You are authorized to run git commit and git push only if you changed code to make a test pass
   (push to main, report the hash). If nothing changed, say "no code changes".
