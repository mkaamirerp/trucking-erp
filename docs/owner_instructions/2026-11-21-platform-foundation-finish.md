# Owner instruction 2026-11-21 — Finish the Platform foundation (verbatim)

Claude, good progress, but the database cleanup is not complete.

**Our requirement remains: Platform and Tenant must both install from empty, provision correctly, and pass all required tests without manual database repair.**

Focus on finishing the Platform foundation.

1. Design a permanent, automated Platform bootstrap based on the correct schema at revision 0050. Evaluate the proposed baseline/stamp approach against a real Alembic bootstrap. Explain how future migrations work, and how existing installations remain compatible.

2. In a disposable PostgreSQL database, prove that the proposed bootstrap creates every required Platform table, including constraints, indexes, sequences, and other schema objects. Compare it against the existing Platform schema. Do not copy the live schema as a shortcut for this acceptance test.

3. Account for the four legacy-only tables and four undocumented tables. Classify which are necessary for a fresh installation and which are preserved only for historical compatibility. Do not blindly recreate obsolete tables.

4. Audit the 27 hash-exempted historical Tenant migrations. Report any unsafe or unexamined SQL. Do not treat a successful final schema comparison as proof that every intermediate operation was safe.

5. Finish tracing backup/restore compatibility and signup recovery after interrupted provisioning.

6. Make the Platform fresh-install test pass normally. An expected failure is not acceptable as the final state.

**Do not fast-forward main, deploy, change live databases, or retire scripts yet.**

You may prepare and test the code-only Platform bootstrap on disposable databases, but stop before any irreversible action or production rollout.

Return the exact bootstrap design, test evidence, remaining failures, and final KEEP / RETIRE / HOLD / LATER decisions.

The objective is one reproducible Platform installation, one reproducible Tenant installation, and one provisioning workflow — with no hidden legacy dependencies.
