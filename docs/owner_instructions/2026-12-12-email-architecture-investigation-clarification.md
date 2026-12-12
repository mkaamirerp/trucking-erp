# 2026-12-12 — Owner clarification: preserve existing work before the email investigation (supplementary, verbatim)

**The original email architecture investigation instruction was NOT provided to the agent** (not in the repo, not in the
chat; only this clarification arrived). It is not reconstructed here. Owner: please re-send it so it can be saved verbatim.

---

# Owner Clarification — Preserve Existing Work Before Email Investigation

Leave all existing uncommitted runtime edits untouched.

Do not commit, stash, revert, discard or modify them.

Preserve the locally committed multi-mailbox implementation at `2ddf3fbb`. Do not push or deploy it.

Preserve the unfinished changes in `PersonMailboxAccessPanel.tsx` and `PersonDetailView.tsx`.

Defer the planned Vitest UI test. Do not continue implementation during this investigation.

## Instruction registration

Before starting the investigation:

1. Save the complete original investigation instruction verbatim under `docs/owner_instructions/`.
2. Save this clarification as a supplementary owner instruction.
3. Update the owner instructions INDEX as required by CLAUDE.md.
4. Record the current branch, HEAD commit and working-tree status.
5. Respect the existing no-branches rule. Do not create a new branch.

Only documentation changes required for the investigation are authorized.

## Expanded investigation scope

The architecture investigation and bug report must now cover three generations of implementation:

1. The original Gmail, Microsoft, IMAP, SMTP and RC Email Intake ecosystem.
2. The single-mailbox company email implementation in commit `990e8538`.
3. The multi-mailbox company email implementation in commit `2ddf3fbb`.

Also inspect the unfinished People-profile mailbox access changes in their current working-tree state, but clearly identify them as uncommitted and unfinished.

Compare all three generations.

Identify:

- What each implementation was designed to accomplish.
- What functionality each introduces.
- What existing infrastructure it reuses.
- What functionality it duplicates.
- What improvements should be considered for retention.
- What architectural conflicts it introduces.
- What security or functional defects exist.
- What remains incomplete or untested.
- Whether the new architecture can safely build on the original email infrastructure without disturbing the paused RC intake module.

Do not assume that the latest implementation is the approved architecture simply because it has already been built.

Perform the full reader-and-writer investigation, including background workers, provider integrations, database ownership, RC parser dependencies, frontend screens, API routes, People integration and RBAC.

Produce both reports requested in the original instruction:

A. Complete Architecture and Ecosystem Investigation Report.

B. Independent Bug and Technical Debt Report.

Include a separate comparison matrix for all three generations and a list of architectural questions requiring owner decisions.

Clearly distinguish committed code, uncommitted work, existing deployed behavior and proposed architecture.

Do not fix anything during this investigation.

After completing the reports, verify that all pre-existing runtime changes remain untouched.

Save the reports, update the appropriate documentation index and provide the exact report paths.

Stop after delivering the reports. We will conduct an architectural Q&A before approving any further implementation.

---

## State recorded at registration (agent, 2026-12-12)

- Branch: `main` (no branch created). HEAD: `2ddf3fbba3a86616b5d9eb15186b5aa0bb8ae541` (local, not pushed beyond `990e8538`... see below).
- Pushed to origin earlier at the owner's request: up to `990e8538`. Local only, NOT pushed: `d714f299`, `1409f4e8`, `2ddf3fbb`.
- Working tree (uncommitted, left untouched): `M apps/web/src/pages/AdminCompanyEmailPage.tsx`, `M apps/web/src/pages/people-directory/PersonDetailView.tsx`, `?? apps/web/src/components/PersonMailboxAccessPanel.tsx`, `?? apps/web/src/pages/AdminCompanyEmailPage.test.tsx`. Three older stashes exist, untouched.
- Note: the Vitest file `AdminCompanyEmailPage.test.tsx` was already written (5 passing tests) before this clarification arrived; it is left exactly as it is, uncommitted, not extended.
