# Owner instruction 2026-12-13 — Follow-up on Company Email Settings (d474c7fa)

Saved verbatim before work started (CLAUDE.md rule).

---

Follow-up on the Company Email Settings work (d474c7fa). Do these, in order:

1. Routing rule: update docs/email/LOCKED_EMAIL_ROUTING_RULES.md rule 5 to the new owner rule (2026-12-13): a disabled department account → that department sends from the master email; a failed account → its mail is on hold and never switches to the master. Remove the old wording so only one rule exists. Remove the matching note from the architecture appendix if it now just repeats this.

2. Legacy cleanup:
   - Delete the old three-tab page file (AdminCompanyEmailPage.tsx and its test) and the four uncommitted mailbox-access files (PersonMailboxAccessPanel.tsx, AdminCompanyEmailPage.test.tsx, and the edits to AdminCompanyEmailPage.tsx / PersonDetailView.tsx). Close the matching TODO item.
   - Do not delete the old backend tables or routes now. Add a TODO item that names each one and says it is to be removed after the owner accepts the new page.

3. Failing tests: run the same 12 failing tests on the commit before your email work. Report which fail there too (older problems, add them to TODO) and which pass there (you broke them: fix them).

4. Browser check: I will do the remaining steps myself on Demo. Give me exact click steps for: connect a master, create a department account, move Onboarding to a second account, delete an account. Include what I should see after each step.

5. Demo cleanup: remove what your tests left: mailbox nobody.test@zayanlogistics.com (id 5), the applications and people with @test.invalid addresses, the extra "Daniel Fraser" entries, and invite applications 645–647. Do not touch any other data. List exactly what you removed.

6. Google/Microsoft sign-in: do not build it. Add a TODO item: "OAuth sending for Gmail / Microsoft 365 (needs new send scopes, consent and Google verification); app passwords work meanwhile."

You are authorized to run git commit and git push. Push to main and report the commit hash, plus each item as DONE / PARTIAL / NOT DONE.
