# Owner instruction 2026-12-13 — Consolidated audit Phase 2 (documentation only)

Saved verbatim.

---

Do not commit or push yet.

Continue the existing audit as Phase 2.

1. Read every original owner instruction marked OPEN
   or PARTIAL, including its subsequent corrections
   and superseding decisions.

2. Independently verify all 82 consolidated items
   against the current implementation.

3. Do not classify anything as Completed — verified
   solely because another document says DONE.

4. Reconcile the approximately 167 TODO checkboxes
   against the 82 consolidated items. Provide a
   traceable mapping so nothing disappears during
   consolidation.

5. Separate implementation status from deployment
   status and owner acceptance.

6. Investigate the email design discrepancy:
   - Approved or proposed visual design.
   - Actual Company Email implementation.
   - Missing Sign in with Google and Microsoft.
   - Existing OAuth infrastructure.
   - Decisions to defer functionality.
   - Whether those decisions were owner-authorized.

7. Investigate the temporary dev_lab router,
   missing HSTS and broken CI configuration guard.
   Document the actual exposure and severity.

8. Extract all 18 owner decisions into a separate
   numbered section. For each provide:
   - Exact question.
   - Background.
   - Available options.
   - Consequences of each option.
   - Your recommendation.
   - Dependencies affected.
   - Whether I previously answered it elsewhere.

9. Identify any implementation that contradicts
   an explicit owner instruction.

10. Update the existing report with corrected totals
    and verification evidence.

Keep the INDEX entry you added.

Documentation only. No application changes, database
changes, deployments, cleanup or legacy removal.

Do not commit or push until I review the final report.
