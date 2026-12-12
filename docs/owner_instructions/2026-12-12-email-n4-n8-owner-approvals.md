# Owner instruction 2026-12-12 — Email decisions N-4 through N-8 (approval)

Saved verbatim before work started (CLAUDE.md rule). Documentation only: no runtime implementation, migration, AWS modification, deployment or infrastructure retirement.

---

# Owner Approval — N-4 through N-8

All remaining owner questions have been resolved.

## N-4 — Email remains mandatory

Owner's exact explanation:

"this for if email is not sent if driver picks up a copy email stil needs to go out for the record who says we handed it sometime they print and put it in the driver box along with paycheck"

Printing, handing over or placing a settlement statement in a driver's mailbox does not satisfy the email requirement.

Outstanding payroll correspondence remains actionable until successfully sent. No manual dismissal based on physical document distribution.

Do not introduce the proposed manual-resolution table for this purpose.

## N-5 — Departmental ownership

Owner's exact explanation:

"yes if HR makes changes he is the one sendin an email payroll send from payroll dispatch from disptch"

Each business department owns its correspondence, including determining which communications are required, initiating sending and resolving failures.

Required correspondence and manual versus automatic sending are separate concepts.

The unified Email Service executes communication. It does not take ownership of departmental business workflows.

## N-6 — Report Not Delivered

Provide an authorized Report Not Delivered action in sending history.

Record the reason, reporting person and timestamp. Return the correspondence to the owning department's Action Required list.

Preserve the original provider-acceptance record. Resend using the current recipient address from the authoritative business record.

Successful resend resolves the outstanding item.

This is shared functionality across departments. No incoming email synchronization is introduced.

## N-7 — Retention

TruckERP adopts a seven-year minimum retention policy for payroll-related records and associated correspondence history, subject to longer applicable legal requirements.

Verify whether the existing People audit infrastructure satisfies this retention requirement.

Reuse existing audit history wherever possible. Do not create duplicate contact-history storage without a demonstrated need.

## N-8 — Email worker infrastructure

Use a separate email worker container with the existing backend codebase and database.

The worker owns queue processing, leases, throttling, permitted retries and crash recovery.

The API must remain responsive while processing individual and bulk email requests.

Do not introduce Redis, another database or another codebase at this stage.

Support future horizontal worker scaling.

## Documentation authorization

Update the following documents:

- Email Architecture Complete.
- Implementation Plan A–F.
- Payroll MASTER.
- Relevant departmental MASTER documents where necessary.
- Owner Instructions INDEX.
- TODO.md where applicable.

Preserve the earlier discussions and owner decisions. Save this instruction verbatim.

Incorporate O-8 and N-4 through N-8 into the physical database proposal, implementation phases and acceptance tests.

Commit and push the documentation changes to main.

Report the commit hash, changed files, remaining technical concerns and verification that the four uncommitted email files and three existing stashes remain intact.

No runtime implementation, migration, AWS modification, deployment or infrastructure retirement is authorized.

Return the revised physical database design and implementation plan for independent review and final owner approval.
