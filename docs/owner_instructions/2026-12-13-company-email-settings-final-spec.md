# Owner instruction 2026-12-13 — Implement Company Email Settings exactly as docs/email/company_email_settings.html (commit 6b71eaa)

Saved verbatim before work started (CLAUDE.md rule).

---

Implement the owner-approved Company Email Settings page exactly as shown in docs/email/company_email_settings.html (commit 6b71eaa). Open it in a browser: the page is the spec, and the implementation instructions are written underneath it. Build it exactly; do not add, remove or rearrange anything. If something can't be built as shown, stop and report.

Key points (all in the file):
- Master email is optional. Department accounts: one line, Departments (checkbox multi-select) + Email + Password + Create; list rows with Test / Edit / Disable / Delete; "Create another one".
- Same page is a skippable step in company setup at signup. Email never stops operations: the action completes, only the email is not sent, and a notice is shown.
- Disabled department account → that department sends from the master email (this changes your current rule). Failed account → on hold, no switch to master. Keep Onboarding in the department list.
- If OAuth sending (Google/Microsoft) needs new scopes or consent, stop and report before building it.

Delete the superseded files docs/email/company_email_settings_approved_mockup.html and docs/email/COMPANY_EMAIL_SETTINGS_UI_INSTRUCTIONS.md so only one design remains.

Run the database check again after your HR remapping. Tests through tools/run_tests.sh on Demo, with real-looking data. Then do the browser check and the end-to-end invite check listed under "Done means" in the file.

You are authorized to run git commit and git push. Push to main and report the commit hash, plus each instruction section as DONE / PARTIAL / NOT DONE.
