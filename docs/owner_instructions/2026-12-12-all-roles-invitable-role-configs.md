# Owner instruction 2026-12-12 — Keep every role invitable: configs for HR, MECHANIC, PAYROLL, SAFETY, OFFICE_ADMIN, OTHER

Saved verbatim before work started (CLAUDE.md rule). Sent while 2026-12-12-dispatcher-cleanup-notes-tests-push-deploy-browser-check.md was in progress.

---

Keep every role invitable. Add configs to APPLICATION_ROLE_FIELDS for HR, MECHANIC, PAYROLL, SAFETY,
OFFICE_ADMIN and OTHER, each a copy of the DISPATCHER config with one change:
- "Dispatch experience" becomes a general "Experience" section: Years of experience in this role
  (None, Less than 1, 1-2, 3-5, More than 5) and "Skills / tools used" (text).
- Position placeholder per role (e.g. "e.g. Mechanic", "e.g. Payroll administrator"); everything else the
  same as Dispatcher (licence or photo ID, SIN, contact, emergency contact, work history and references,
  documents: résumé optional, SIN card, employment verification, void cheque).
Enable all of them in the invite dropdown. No role-specific extras yet; the owner tweaks each role after a
browser test. Include one invite of each new role in the Demo browser check (open the link, check the steps
show the right sections, no submit needed). Delete nothing for these roles.
