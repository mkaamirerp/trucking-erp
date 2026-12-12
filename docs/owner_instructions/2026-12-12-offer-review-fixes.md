# 2026-12-12 — Offer review findings: fix #1,2,3,4,5,7,8; investigate #6 (owner, verbatim)

Proceed with fixing #1, #2, #3, #4, #5, #7 and #8.

For #2, do not simply refuse signing whenever the template changes. An outstanding offer should remain signable using the exact original agreement, regardless of subsequent template deployments. Preserve the original PDF content and attach the signature evidence without regenerating the contractual wording.

For #6, investigate the complete final approval transaction before making changes. Follow the data from the accepted agreement through People, Payee, CompensationProfile and Payroll.

Determine whether the exact signed terms are applied or whether the system reads mutable application data. Also verify whether the database prevents an accepted agreement from existing without a signature record, rather than only enforcing the reverse relationship.

Report your findings on #6 before implementing its correction.

Keep the changes narrowly scoped. No unrelated redesign. Record all fixes in the existing domain documentation.

(Findings list: 1 withdraw after hire; 2 signed PDF regenerated; 3 revoked link race; 4 expiry race; 5 consent not frozen; 6 approval trusts status; 7 resend email order; 8 date.today vs tenant timezone.)
