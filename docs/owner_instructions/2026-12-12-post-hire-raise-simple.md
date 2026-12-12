# 2026-12-12 — Post-hire compensation changes: simple raise (owner, verbatim)

Owner decision — Post-hire compensation changes:

1. No new agreement is required for a routine pay raise.
2. No employee signature or acceptance workflow is required for the raise.
3. The admin changes the rate through the existing People compensation profile.
4. The admin selects the effective date.
5. The system creates a new compensation version and preserves the previous rate and history.
6. The system sends an email notifying the person of the new rate and effective date.
7. Payroll automatically uses the applicable compensation version.
8. Preserve the original signed hiring agreement unchanged.
9. Record the admin responsible for the change using the existing audit mechanism.

Do not build a compensation amendment agreement workflow for routine raises. Do not introduce new approval stages, tables or RBAC changes.

Keep it simple. Update the existing MASTER with this owner decision.

Email wording (owner's sample):

Hi John,

Please be advised that your compensation rate has been updated.

Previous rate: $0.65 per mile
New rate: $0.70 per mile
Effective date: April 15, 2027

Your new rate will automatically apply to eligible work performed from the effective date.

Thank you.
