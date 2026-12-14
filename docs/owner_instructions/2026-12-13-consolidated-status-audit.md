# Owner instruction 2026-12-13 — Consolidated status audit (documentation only)

Saved verbatim.

---

Do not change any application code yet.

1. Read TODO.md completely.
2. Read docs/owner_instructions/INDEX.md completely.
3. Follow every OPEN and PARTIAL instruction to its original document.
4. Cross-reference everything against the current implementation.
5. Identify duplicates, outdated instructions and completed items
   that are still marked open.
6. Identify dependencies between modules.
7. Identify any owner-approved decisions that remain unimplemented.

Produce one consolidated report grouped by module.

For every item include:
- Reference and source document
- Original requirement
- Current implementation
- What remains outstanding
- Dependencies
- Whether an owner decision is required
- Recommended priority
- Risk if left unfinished

Classify each item as:
- Completed — verified
- Implemented — awaiting Demo acceptance
- Partially implemented
- Not started
- Blocked by owner decision
- Blocked by dependency
- Intentionally deferred
- Obsolete or duplicate

Provide totals by module and classification.

Also reconcile the reported 11 failing tests because
3 + 1 + 5 = 9, not 11. Identify the missing two.

Save the report under docs/ for future agents.

Do not modify TODO.md, existing instructions, application code,
database, containers or deployments. Documentation report only.
