# People Directory UI — parity checklist (before legacy cutover)

Use **classic** layout at `/operations/people/legacy/:personId` as the reference. New Directory person tabs must expose the same API behavior.

## Routes

- [ ] Overview, Directory, New hires, Groups, Roles, Employment ended, Audit, Sign-ins rails load
- [ ] Person `/:personId` and `/:personId/:tab` deep links
- [ ] Classic list at `/operations/people/legacy`

## Person — functional parity

- [ ] Save core person fields (Personal tab / classic)
- [ ] Suspend / Disable / Reactivate with reason
- [ ] Documents panel (request, review, uploads)
- [ ] Hire application / immutable packet read-only
- [ ] Driver profile patch when DRIVER role active
- [ ] Driver person extension panel guards
- [ ] Compensation panel guards
- [ ] Operational driver visibility
- [ ] Maintenance audit (Activity tab)
- [ ] Account & security sections
- [ ] Job roles read-only (not conflated with Admin RBAC)

## Product rules

- [ ] Terminated rail uses `termination_date`, not DISABLED
- [ ] New hires copy is occupation-universal; bridge labeled honestly
- [ ] No extra Hire button beyond existing Combined/Segmented API behavior

Owner sign-off: _______________  Date: _______________
