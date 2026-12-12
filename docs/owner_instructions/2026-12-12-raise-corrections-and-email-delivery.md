# 2026-12-12 — Outstanding raise corrections, company email, rebuild Demo (owner, verbatim)

Good. Before rebuilding Demo, complete the outstanding corrections we already discussed:

1. Synchronize agreed_terms with the new compensation rate without modifying historical records.
2. Use the company's timezone instead of UTC for effective-date validation.
3. Implement the previously discussed pay-period boundary validation so a raise cannot cause Payroll to fail.
4. Read and run the existing test_people_workspace_compensation.py to check for regressions.
5. Complete the separate company email configuration instruction using IONOS, if supported. Do not use the OTP noreply sender for compensation notifications.
6. Test actual email delivery to an authorized test email address.

Then rebuild and restart Demo, confirm container health and verify the compensation change through the running application.

No new agreements, signatures, RBAC changes, tables or migrations. No production deployment.
