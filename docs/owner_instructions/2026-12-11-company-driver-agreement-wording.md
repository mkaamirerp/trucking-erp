# 2026-12-11 — Company Driver agreement wording, field map and wording rules (from the owner)

Current version: the owner's second paste, same day (adds commission wording and the Business Number / HST rules; the first is in git history, commit 77e6233e).

Owner's words with it, verbatim:

> Pay week in arreaers comes from comensation setup you need to undersatnd this this agrrement is a template most of the fields come from DB compensation form i think this was in my instructions any way here is the new form

Form, verbatim:

````text
11036696 Canada Inc.
2450 Matheson Blvd E, Mississauga, ON L4W 4Y8
+1 905 555 0142 · hr@example.com
Agreement AG-0001, version 1
Sent December 7, 2026
Offer valid until December 13, 2026
Employment Agreement
Company Driver

1. Parties
This agreement is between 11036696 Canada Inc. (the "Company") and Marisol Vega (the "Employee").

2. Position
The Company employs the Employee as a Company Driver, operating Company trucks and trailers. The work is long-haul, driving solo. The province of employment is Ontario. The Employee reports to the Company and follows lawful directions from Company dispatch and management. No dispatch instruction changes this agreement.

The Employee must hold and keep a valid Class AZ licence, a satisfactory driving abstract, a valid medical certificate, and any documents required to cross the border (such as a passport or FAST card) when assigned to cross-border work.

3. Start date and probation
The hire date is December 14, 2026, and the first working day is December 15, 2026. The first 3 months are a probation period. Nothing in this clause reduces the Employee's minimum rights under the employment standards law that applies to the Company.

4. Pay
Pay method    Per mile
Rate per mile    $0.62 CAD
Empty miles    Paid at $0.40 per mile
Detention    $20.00 per hour
Extra stops    $25.00 per stop
Miles are calculated by the Company's routing system for each trip, and the Employee can see them on every pay statement.

The Company reimburses approved work expenses (such as lumper fees, scale tickets and parking) when the Employee submits receipts. The Company may give a cash advance at the Employee's request; an advance is repaid from the Employee's pay only as the Employee agrees in writing when the advance is given.

5. Pay schedule
The Employee is paid every two weeks, on Friday. Pay is paid one week in arrears: each pay day pays for work up to the end of the previous week, so trip records and paperwork can be completed. The first pay day is one week after the end of the first week of work.

6. Hours of work and overtime
The Employee follows the hours-of-service rules and records all duty time on the electronic logging device. Overtime is paid at one and a half times the regular rate for hours worked over 60 in a week, as required by the employment standards law that applies to the Company. Hours vary with assignments, and the Company does not guarantee a minimum number of hours or miles.

7. Vacation pay
Vacation pay is 4% of wages, paid with each pay. The Employee receives public holidays and holiday pay as required by the employment standards law that applies to the Company.

8. Deductions
The Company deducts income tax, Canada Pension Plan contributions and Employment Insurance premiums as required by law. Income tax is based on the TD1 forms the Employee completes. The Company makes no other deduction from wages unless the law allows it or the Employee agrees to it in writing.

9. Driver responsibilities
Hold a valid licence of the required class, and tell the Company right away if it is suspended, restricted or about to expire.
Follow hours-of-service rules, keep accurate logs, and comply with drug and alcohol testing requirements.
Complete pre-trip and post-trip inspections, and report defects, accidents and incidents immediately.
Carry no unauthorized passengers, and use Company equipment only for Company work.
Submit bills of lading, proof of delivery and receipts promptly.
10. Company property
Trucks, trailers, keys, logging devices, fuel cards, documents, ELD records and any other equipment or records the Company provides remain Company property. The Employee returns them in good order when employment ends.

11. Confidentiality
The Employee keeps customer, rate and shipment information confidential, during and after employment.

12. Ending employment
Either party may end employment by giving the notice required by the employment standards law that applies to the Company. Nothing in this agreement gives the Employee less than that law requires. Final pay, including any vacation pay owed, is paid within the time that law requires.

13. General
This agreement, together with the Company policies given to the Employee, is the whole agreement. Any change to pay or terms is made by a new written agreement that both parties sign. The laws of Ontario and the federal laws of Canada that apply govern this agreement.

For the Company
Amir, Owner
Employee
Marisol Vega
Signed electronically, see below
Electronic signature record: agreement AG-0001 v1 · template company-driver v1 · document fingerprint 3f9a…c21e · signed (time of signing) · IP address recorded
Sign this agreement
Read the agreement above before you sign. Your typed name is your legal signature.


I have read this agreement, and I agree to sign it electronically. I understand my electronic signature has the same effect as a handwritten one.
Type your full legal name
Marisol Vega
Sign agreement
Decline
Draw signature instead
Field map
Where every field comes from. Rows marked new have no home in TruckERP yet.

Field    Source    Shown when
company.legal_name    company_profile.legal_name    always
company.address    company_profile.address_street, address_city, address_region, address_postal    always
company.phone    company_profile.company_phone    always
company.email    company_profile.company_email    always
company.operating_name    new: company_profile    if set: "operating as"
signer.name, signer.title    new: who signs for the company    always
party.term, agreement.title    from HiringTerms.pay_type through the wording table below (never the raw code)    always
party.legal_name    payroll: the person's legal first and last name as confirmed on the application; inc / oo: HiringTerms.corporation_legal_name    always
designated_driver.name    the applicant's legal first and last name (the person being hired)    inc / oo only
agreement.number, version    compensation_agreements.agreement_no    always
agreement.sent_at, expires_at    compensation_agreements.sent_at, expires_at; expires_at = sent date + offer validity days, or the day before the hire date, whichever is earlier    always
From the compensation page (HiringTerms, frozen in terms_snapshot at send)
terms.driving_kind    driving_kind: long_haul, city_local, shunt_yard    always
terms.team    team: no (solo), primary, co_driver    always
terms.province    province (also the governing-law line)    always
terms.licence_class    new: hiring terms    driver roles
terms.hire_date, start_date    hire_date, start_date    always
terms.probation    new: hiring terms    if set
terms.method    method: mile, hour (salary for non-drivers)    always
terms.rate    rate_per_mile, or hourly_rate, or salary    by method
terms.currency    currency: CAD, USD    always
terms.empty_rate    empty_miles, empty_rate    method mile and empty_miles = paid
terms.detention_rate    detention_rate    if set
terms.stop_pay    stop_pay    if set
terms.frequency, payday    frequency; payday (weekly/biweekly) or payday_first, payday_second (semi-monthly)    always
terms.arrears_weeks    hold_weeks (label on the compensation page: "Paid in arrears"): 0, 1, 2    0 = sentences removed
terms.overtime    overtime: 40, 44, 50, 60, none    none = sentence changes
terms.vacation    vacation_pct or vacation_weeks; vacation_method    always
terms.cpp, terms.ei    cpp, ei: deduct or exempt    exempt = removed from sentence
Filled at signing
signature.*    agreement_signatures: signer_name, signed_at, ip_address, signed_pdf_sha256    after signing
How values are written in the contract
Rules for the template engine. The database keeps its codes; the contract only ever shows the wording.

Never print a raw code. Every coded value (pay type, driving kind, frequency, payday and the rest) goes through the wording table below. A code with no wording entry stops the send with an error naming the field; it is never printed as-is.
No blanks. A required field that is empty stops the send and lists the missing fields. Optional rows (empty-mile rate, detention, stop pay, probation, arrears) are removed, never left as "$" or "0".
Dates are written in full: December 14, 2026.
Money: two decimals for rates under $1 and amounts with cents ($0.62, $20.00, $25.00), with thousands separators ($2,100.00), followed by the currency once per table (CAD / USD).
Percent: 4%, 4.5% (no trailing zeros).
Names exactly as confirmed on the application or company profile. Never use an all-capitals value from a licence barcode; if only that exists, the send stops and asks for the confirmed name.
Company line: legal name, then "DBA <name>" only if a DBA is set.
Field    Code    Contract wording
pay_type → party.term    payroll    Employee · title: Employment Agreement
inc    Contractor (the corporation) + Designated Driver · title: Driver Services Agreement
oo    Contractor (the corporation) + Designated Driver · title: Owner-Operator Services Agreement
driving_kind    long_haul    long-haul
city_local    local city
shunt_yard    yard shunting
team    no    driving solo
primary    as the lead driver of a team
co_driver    as a co-driver on a team
method    mile / hour / salary    Per mile / Hourly / Salary
comm    Commission: <commission_pct>% of the Gross Load Pay. Contract sentence: “Gross Load Pay is the amount the Company sets for each load, excluding HST, and is shown on every pay statement.” Source: the load's customer_rate (not the rate confirmation / broker rate). Example: RC $2,300, customer rate $2,100 → commission is on $2,100. Applies to any role whose form uses commission.
empty_miles    paid / no    row shown with the empty-mile rate / row removed
frequency    WEEKLY    every week, on <payday>
BIWEEKLY    every two weeks, on <payday>
SEMI_MONTHLY    twice a month, on the <payday_first> and the <payday_second>
MONTHLY    once a month, on the <payday_first>
payday    1 … 7    Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday
payday_first / second    1 … 31, Last day    1st, 2nd, 3rd … 31st, last day of the month
hold_weeks (Paid in arrears)    0 / 1 / 2    arrears sentences removed / one week / two weeks
overtime    40 / 44 / 50 / 60    “hours worked over <n> in a week”
none    overtime sentence replaced by: “Overtime is paid as required by the employment standards law that applies to the Company.”
vacation_method    every_pay / accrue    paid with each pay / saved and paid when vacation is taken
vacation    vacation_pct / vacation_weeks    <n>% of wages / <n> weeks of paid vacation per year
cpp, ei    deduct / exempt    named in the deductions sentence / left out of it
business_number (Federal ID)    value / empty    contractor agreements (inc, oo): the corporation's Business Number; if empty print XXXXXXX (exception to the no-blanks rule; does not stop the send)
hst_number    value / empty    Driver Inc. (Canada): “HST registration number: <n>” and the HST clause; if empty print XXXXXXX. Owner-operator: no HST line or clause (owner rule 2026-12-10). US rules not handled yet.
currency    CAD / USD    CAD / USD
province    stored name or code    full province name (Ontario)
````

## Follow-up, same day: who signs for the company (verbatim)

> signed by who sends the form on the behalf of company who ever is a logged in user to send a form yes company signer and operating name

## Follow-up, same day: real send test (verbatim)

> once we are done we have to click send right so use any applicant but try to by pass or change there emaill address to check it you can use attiaamir@gmail.com we have to be creative it a real test only thing we are manupulating is email

## Follow-up, same day: probation choices (verbatim)

> ok probation should have select able field 30 days 60 Days 90 Days

## Follow-up, same day: fields appear based on the selection (verbatim)

> OK here is the thing When I select city driver then team driver is unessary there is no need for that so what we can do is show the field based on selection once we select then next field should show check how fields show up based on selection make a change but dont deploy yet check and test at yourself before deploy I ma check now decline offer see how it goes

## Follow-up, same day: reason when an offer is declined (verbatim)

> Ok i do that we need explanation from Harpreet or applicant so we will know what is the reason we need to see his right side column on top we need to see it is rejected by and the reason on resend it should dispaaper may be admin pt the wrong hourly rate

## Follow-up, same day: no approval without the offer (verbatim)

> without sending the offer approval button works it should not if clicked it show have a pop up please send the offer to applicant before you can approve the application and I also get this message when i Click on approve without sending the agreement
>
> [pasted screen: "Cannot approve: Another person in this company already uses this email"]
