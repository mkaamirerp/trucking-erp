# Consolidation steps 1-4 approved (2026-12-06)

Verbatim:

Approved. Proceed with consolidation steps 1–4.

1. Commit the outstanding owner instructions.
2. Merge foundation/scenario-01 into main, preserving both histories.
3. Resolve the INDEX conflict without losing any owner instructions.
4. Verify the migration chain and compare the merged application code against foundation.
5. Run appropriate before-and-after tests. Read every test before running it on Demo. Do not run tests that reset, delete or permanently alter existing scenario records.
6. Push main.
7. Do not deploy yet.

Preserve the foundation branch, working directory, stopped containers, volumes, backups and ~/f01 files.

The old baseline is historical only. Do not restore it.

Do not fix unrelated existing test failures during consolidation. Record them separately.

Regarding currency:

- No automatic currency conversion in the Load module.
- Per-mile compensation is always in the company's currency.
- Payroll conversion using the manually entered bank exchange rate remains as documented.
- Do not mix the Load currency feature with Payroll currency corrections.

Do not start the currency implementation until consolidation is completed and reported.

Save this instruction verbatim, update the INDEX, complete the consolidation and provide one report.
