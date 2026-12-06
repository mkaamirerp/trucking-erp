# Before merging: payroll audit, Step 5 check, authorities, is_sample, regression runs (2026-12-06)

Verbatim:

Good report. This answers my concern about preserving the existing Dispatch logic.

Before merging:

1. Fix the Payroll audit gaps using the existing centralized audit system. Do not create another audit system.

2. Do not blindly restore the old Driver Setup requirement. First verify that the new Step 5 captures, validates and saves all the required information. Compare it against our approved hiring documentation. We do not want duplicate entry or duplicate validation.

3. Verify that Combined and Segmented hiring continue to respect their respective approval authorities.

4. Explain why the is_sample flag and Demo sample checkbox exist in the application schema and production UI. Is this necessary, or is it scenario-specific logic that belongs in test tooling?

5. Run the Dispatch, Trip, Load, custody, assignment and future movement plan regression tests against both the original main and foundation using separate throwaway databases. Do not touch Demo.

6. Distinguish existing failures from regressions introduced by foundation.

7. Keep the existing financial-history deletion restrictions. Do not weaken them to make test cleanup easier.

Do not merge or deploy yet.

Save the findings and report back. Stay focused on consolidation, functional preservation and compliance with our existing Golden Rules.
