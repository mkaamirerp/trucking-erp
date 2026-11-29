# TruckERP — Bugs: conversation and independent audit archive (2026-11-28)

**Working branch: `people-slice-1`.** This folder preserves the previously unsaved detailed analysis from ChatGPT, the owner-shared DeepSeek verdict, and AGY's actual supplied report. **Documentation only; no implementation or database changes authorized.** Keep these historical evidence files intact; annotate supersession and fixes separately rather than silently rewriting the record.

## Archive of original evidence

1. **[ChatGPT / DeepSeek complete recovered investigation](CHAT_DEEPSEEK_DATABASE_AUDIT_RECOVERY_20261128.md)** — full reconstructed technical record of original 14 findings, DeepSeek's five-point verdict, owner architecture decisions, cross-domain issues, AGY discoveries, DB-23–DB-62 detailed inspection targets and safe fix sequencing. **Reconstructed, not claimed to be a verbatim full conversation export.**
2. **[AGY Priority 1 — original 257-line report](AGY_PRIORITY_1_AUDIT_20261128.md)** — exact uploaded text of AGY investigation, including the P1-01–P1-12 findings, source file:lines, recommendations, correction sequence and unverified areas. **AGY reporting is not independently reproduced runtime test evidence.**

## Current issue tracker and authority
- **[DB integrity MASTER](../reports/db-integrity/MASTER.md)** — concise cross-index of DB-01–DB-22, DB-23–DB-62 investigation topics and AGY P1-01–P1-12; check this for tracking, the two archive reports above for full context.
- **[Golden Rules](../architecture/GOLDEN_RULES.md)** — binding approved architecture; not evidence the code currently complies.
- **[Main GPTMASTER](../../GPTMASTER.md)** — project-wide authority and source links.
- **[Payroll MASTER](../payroll_settlements/MASTER.md)** and **[RBAC MASTER](../rbac/MASTER.md)** — preserved earlier Payroll, universal source deduction/dispute, pay schedule and RBAC decisions.

## Integrity and handling
- DB-01–DB-22 = issues and decisions from initial audit; **not all confirmed bugs**.
- DB-23–DB-62 = future investigation scopes; **not 40 extra confirmed bugs**.
- AGY P1-01–P1-12 = agent-reported concrete findings, includes **P1-08 NOT A BUG (with caveat)**.
- Do not replace historical reports with short summaries, drop source evidence, or invent test results.
- New proven issues should be linked here and in DB integrity MASTER, with file:line, actual branch SHA, reproduction, readers/writers and relevant Golden Rules.
- No fixes, migrations, PR merges to main, or production operations are authorized by an archived report.
