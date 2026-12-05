make an exact desing like mock up 

# Instruction for Claude (EC2) — Hiring stages and the Compensation step
 
**Save this file verbatim first** as `docs/owner_instructions/2026-12-05-hiring-stages-and-compensation-screen.md` and add an INDEX row (CLAUDE.md rule). Then work.
 
## The spec
The spec is the **approved mockup** plus the docs. Build what they show, nothing more. Don't add, rename or rearrange anything that isn't in them.
- `docs/application_onboarding/compensation_mockup.html`: the screen, plus the rules and decision log at the bottom of the file.
- `docs/application_onboarding/MASTER.md` §1.0: hiring stages, offer statuses, checks per stage.
- `docs/people/MASTER.md` §1A item 2: the three driver types.
- `docs/payroll_settlements/MASTER.md` §3A–§3D, §3F, §3G: what the compensation step saves and the agreement to sign. **Read only.** See "Not in this task" below.
 
If the code or docs disagree with the mockup, or something is not decided, **stop and ask the owner**. Never decide it yourself.
 
## Scope: hiring and the compensation step only, NOT payroll
 
### 1. Map first, no code (STOP after this item)
Read the current onboarding code (Combined and Segmented, screening, `hr-approve`, People → New hire, the compensation/employment setup cards, the approve check). Report one short table: for each mockup section and each hiring stage, list
- what exists today (file, endpoint, table),
- what will be reused,
- what is new,
- what will be removed.
 
Also give a **"do not create" list** naming the existing services and tables that must be reused instead of new ones. **Wait for the owner to approve the map before any code.**
 
### 2. Hiring stages (Onboarding MASTER §1.0)
- Seven stages: Application received → Screening completed (recommends) → Application approved (still a draft, no Person; opens compensation) → Offer prepared → Offer sent → Offer accepted (signed) → Final approval — Hired.
- The stages are the same in Combined and Segmented. Only the admin who acts changes. Combined is no longer one click.
- **No Person row before the final approval** (hard rule).
 
### 3. Compensation step, exactly as the mockup
- **Pay type:** a Driver application shows three types (Driver on payroll / Driver incorporated-LLC / Owner-operator incorporated), with the applicant's pick preselected and changeable. Any other role shows Employee, with no choice.
- Sections show or hide by setup, as in the mockup's table: pay method, detention/stop pay (drivers), pay schedule, employee pay rules, pay to, escrow (drivers), O/O deductions.
- **No duplicate entry:**
  - name, DOB and SIN come from the application;
  - corporation name, BN and HST number are shown read-only;
  - TD1 claims and bank are **not** typed by HR.
- **Save** never blocks.
 
### 4. Offer
- **Send offer** generates the agreement PDF and sends one web page with three separate documents: the agreement to sign (required), the TD1 tax forms and the direct deposit form (both optional).
- Offer statuses: Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded.
- **Withdraw and revise** sends a new offer; the old one becomes Superseded.
- A declined offer does **not** reject the application.
- Terms are locked once the offer is sent.
 
### 5. Checks per stage (Onboarding MASTER §1.0 table and the "Approve check")
- **Final approval** is refused until the agreement is signed and compensation is complete (must-fix).
- TD1 and bank never block final approval: no TD1 means the basic amount; no bank means a cheque.
 
### 6. Final approval
Final approval creates the Person, the employment record, the Employee ID and the approved compensation, which is effective-dated. The signed PDF is kept with the application and on the Person.
 
## Not in this task (do not build)
- Payroll calculation of any kind: CPP/EI/tax, vacation accrual, overtime pay, stat holiday pay, the pay item list, pay runs, T4/T4A.
- Hired vs Ready for work statuses and Dispatch gating.
- One corporation with several people or trucks.
- The application-form changes for corporation and truck details: show those fields read-only if the data exists, otherwise empty.
 
**Open, ask the owner, do not decide:**
- payday for Driver Inc./LLC (company setting or per person);
- ID series and worker-type name for Driver Inc./LLC.
 
## Done means end to end, on Demo, through the real screens
Run one application of each through every stage to Hired: Driver on payroll, Driver Inc./LLC, Owner-operator Inc., and one Mechanic. Show:
- no Person exists before the final approval;
- the offer page and its signature;
- a withdraw/revise;
- a refused final approval before signing;
- the Person after the final approval, with the right compensation.
 
Tests passing alone is not proof.
 
## Git
Commit and push to `main` (CLAUDE.md: no branches). Each commit message names the item number.
 
## Final report (short, in the terminal)
- Each numbered item 1–6 as DONE / PARTIAL / NOT DONE.
- What was verified on Demo.
- What is open.
- Commit hashes.
 
No work history.

## Owner answers to the map's questions (2026-12-05, verbatim)

> do on foundation branch  now you run the approve based on this mock up not a driver setup card in comensation thats exacltly what we do you can say driver setup card 3: yes 4 Ignore for righ now 5 ignore explain 6 7 ignore 8 ignore 9 ignore 10 yes 11 ignore ignore ELD and remove eld part from docs

## Owner confirmation (2026-12-05, verbatim)

> yes

Confirms: one **Recommend** button at Received; Final approve works without a signature for now and stages 4-6 are shown inactive; Driver Inc./LLC screen and Save are built, Final approve blocked for that type.

## Owner follow-up (2026-12-05, verbatim)

> we are missing company we have owner operator Driver Inc

> company means driver on payroll company hired him as an employee and deduct taxes

Applied: the driver type labelled "Driver on payroll" is renamed **Company driver** (screen, application form, mockup, People MASTER).
