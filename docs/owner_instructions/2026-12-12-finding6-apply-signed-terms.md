# 2026-12-12 — Finding #6: apply the signed agreement at final approval (owner, verbatim)

Approved to fix #6 with the following requirements.

1. Apply contractual terms directly from the signed agreement snapshot. Do not use mutable application setup as the authoritative source.

2. Verify the agreement hash, signature record and signed PDF evidence before final approval.

3. Close all alternative editing routes, including compensation-setup, employment and work-details, wherever they modify contractual terms. Use one shared locking rule rather than duplicating the logic across routes.

4. Do not unnecessarily lock unrelated application information that is not part of the agreement.

5. If contractual terms need correction before hiring, withdraw the existing offer and issue a new version requiring a new signature.

6. Final approval must be atomic. If People, Payee, CompensationProfile or agreement linkage fails, the entire hiring transaction must roll back. Do not allow a partially hired person.

7. mark_applied must not silently succeed when the required compensation profile is missing.

8. Preserve the existing approval modes and do not break worker types whose agreement templates are not yet implemented.

9. Test direct API attempts to modify signed terms, not just the UI.

10. Update the existing onboarding MASTER with the final rules.

Deploy to Demo only after completing #6. Then perform actual send, sign, withdraw and final approval tests, including verification that the resulting Payroll compensation matches the signed agreement.

No production deployment.
