# Merge foundation into main approved (2026-12-06)

Verbatim:

We are drifting away from our original objective, which is branch consolidation.

Stop expanding the scope. We are not trying to fix every existing problem before merging.

The functional preservation investigation is complete, the Payroll audit gap is fixed, the two stale tests are fixed, and is_sample has been removed.

Proceed with the merge:

1. Merge foundation/scenario-01 into main, preserving both histories.
2. Preserve all owner instructions, business decisions, documentation and application functionality from both branches.
3. Resolve the INDEX conflict without losing any entries.
4. Verify the merged application code and Alembic migration chain.
5. Commit and push main.
6. Preserve the foundation branch, working directory, backups and reset tooling.

Defer the additional Dispatch smoke tests until after consolidation. Record them as outstanding work.

Do not deploy, migrate or modify Demo data during this consolidation.

Do not introduce any additional fixes, tests, features or architectural changes.

Our global rule is one authoritative development branch: main. The foundation branch was a temporary exception.

The merge and push are approved.

Give me one short consolidation report with the final commit hash, migration head, resolved conflicts and outstanding items. Then stop.
