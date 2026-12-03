# Owner decisions 2026-12-02 — compensation, Combined/Segmented, effective date (chat, verbatim)

> since onboarding and HR one piece we need to decide how to handle this we are in discussion mode

> since we are combining onbording and Hr and people together so we dont need combine and segmented approch

> yes keep Combined/Segmented as it is

> HR pick the affective date

> not beyond what is already paid or the payrun has been done

Recorded as:
1. Combined/Segmented stays as it is; compensation is one section, filled in wherever the final approver works.
2. After hiring, the same section on the Person's profile is used for changes.
3. HR picks the effective date; earliest = day after the last pay run (paid or processed); missed amounts = one-time adjustment on the next pay; old terms kept; new agreement to sign.

## Later the same evening — three driver types (verbatim)

> 3

> I like this you checked it real quick on application Link we pick one of the roles like DRiver dispatcher so we send a link or form based the application Driver stays but we need to make few changes to our Application Just as you sugested on top Application goes as a driver then he checks he is an owner operator or corporation for driver payroll we will have a seprate roll Driver/Payroll

> Driver/Payroll it not a role basically admin will decide what kind of application i need to send basically role is still a driver

> and anser to you other question HR picks OO or company which is fine in big company hiring admin may talk to a person on the phone and say i am interested in this roll But HR has no clue which roles they are hiring for so lets applicant pick the rolle Driver OO company with Corporation
> to make things simple for you there are only three types driver on a payroll Driver incorporated/LLC and Owner Operator Incorporatted we need to desing our application and comensation based on that

> (sole-proprietor owner-operator) no right now

Recorded as:
4. Role stays Driver; applicant picks one of three types: Driver on payroll, Driver incorporated/LLC, Owner-operator incorporated.
5. HR / hiring admin sees the pick at review and can change it.
6. Form and compensation follow the type.
7. Staffing and Contractor gone for drivers; type 2 replaces Contractor.
8. No sole-proprietor owner-operators for now.

## Later the same evening — pay item list and fields by pay setup (verbatim)

> yes and do not use lay over use overtime

> fields are based on an application payroll does not need all that Fuel, tolls, insurance, ELD, plates, IFTA, parking, escrow so think based on types we discussed dont forget there are more people in the company other then drivers accountant mechanic and ...........so do it again which app will see what kind of fields

> ok lets do it you have the mockup

Recorded as:
9. One pay item list for earnings and deductions; each person's agreement picks items (Payroll MASTER §3G).
10. No layover; overtime is used instead.
11. Compensation screen fields follow three pay setups: Employee (non-driver roles + Driver on payroll), Driver Inc./LLC, O/O Inc. — mockup rebuilt to match.

## Later the same evening — no duplicate fields (verbatim)

> there are some fields are prepopulted from application SIN comes from application its is required on Emloyee on payroll DOB comes from Application IN DL  Name come from Application and it is already there from DL for this if you check onboarding application then you will see the duplication

Recorded as:
12. Compensation screen does not re-enter name, DOB or SIN; they come from the application (SIN required for Employee on payroll). Corporation name / BN / HST number to be collected on the application and shown read-only.

## Later the same evening — screening vs HR final approval, new-hire forms (verbatim)

> there has to be distiction application came in as approved to HR either hiring ADMIN in HR did it and in comensation page all check but HR is a second Eye we do not ask for many things on Application phase like bank info it there but user does not have to provide it Basic dedution or dependent form need to go out either webpage to fill or PDF that is required when HR is processing it Approved application on screening is a sugestion not an aproval HR has a final aproval once HR approves it then it shows all the comensation form you can check this stepp with other apps as well

> ok lets save them

Recorded as:
13. Screening approval = suggestion; HR = second eye, final approval.
14. Application: bank fields optional.
15. After final approval, new-hire forms go out (web page or PDF): TD1 federal + provincial, bank, agreement to sign; HR finishes when back. Admin does not type TD1 claims or bank.
Open: A (terms before Approve, person's forms after) or B (compensation form only after HR approves). Mockup screen not yet updated.

## Later the same evening — hiring stages (verbatim)

> B

> remeber this is a first approve application is still in draft final one comes after comensation

> before we do that we need to refer to to our three apps on git see how they handel it

> which one you like the best or we cherry pick

> yes   (to the cherry-picked flow)

> yes   (save and update the mockup)

Recorded as:
16. B: compensation opens only after HR approves the application; the application is still a draft (no Person); final approval comes after compensation.
17. Hiring stages (Frappe HR + Odoo cherry-pick): Screened → HR approved (draft) → Send offer (agreement + TD1 + bank form) → Signed (required) → Final (creates Person). TD1/bank not required for final. Warning if start date passes before final. Combined goes through the same stages (replaces one click). "Deductions before signature" superseded.
Open: conflict with "Approve check" (ignore rates/deductions at final) — owner to decide.

## 2026-12-03 — GPT review of the hiring design (verbatim owner reply)

> I agree what we discuss is correct gpt is not aware of it but what you like you can update it he had some good sugestions agreed

(The owner pasted a GPT review; the owner's agreement covers the points Claude recommended taking.)

Recorded as:
18. Taken: 7 stage names; offer statuses (Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded) with withdraw/revise, declined ≠ rejected; checks per stage; Hired vs Awaiting start / Not ready / Ready for work; three separate documents (bank change needs no new agreement, rate change does); current/upcoming/previous agreements on the Person; fields driven by independent factors in code.
19. Not taken (kept as decided): new Employee ID when the employment type changes; Driver Inc./LLC stays a type; one corporation with several people/trucks deferred with Payroll MASTER §3B row 12.
