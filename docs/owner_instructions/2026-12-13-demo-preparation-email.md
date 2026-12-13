# Owner instruction 2026-12-13 — Demo preparation for the Company Email browser test

Saved verbatim before work started (CLAUDE.md rule).

---

Approved for Demo preparation only.

1. Use EMAIL_SSM_ENV=demo. Keep Demo mailbox credentials separate from production and platform credentials.
2. Prepare the minimum required IAM permissions for the Demo tenant's email credential path.
3. Commit the two protected worker configuration files using the established approval mechanism.
4. Take and verify the tenant_demo database backup.
5. Confirm the migration target is tenant_demo only, then apply em03.
6. Rebuild the required API, frontend and Nginx images.
7. Start the email worker and verify container health and memory consumption.
8. Preserve the previous working images for rollback.
9. Verify the API and application startup through the terminal.

Once Demo is ready, give me the exact page URL.

I will personally enter my IONOS email address and password, click Test, and verify the result through the browser.

Do not configure my mailbox yourself. Do not proceed with departmental integrations until I confirm the test succeeds.

No production changes. No Gmail intake changes. No additional architecture work.
