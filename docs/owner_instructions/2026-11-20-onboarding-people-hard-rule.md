# Owner instruction: HARD AND FAST RULE — who reaches People and when (verbatim)

Status: PARTIAL 2026-11-20 (docs done, code not done; see INDEX)

HARD AND FAST RULE CHECK ALL DOCS IF ANY CONFLICT REPLCE IT REAGRDLESS OF COMBINED OR SEMENTED MODE NO ONE MAKES IT TO PEOPLE TILL APPLICATION IS FININSHED IN COMBINED MODE YOU CLICK APPROVE THEN IT MOVES TO PEOPLE AS ACTIVE a ROLE MUST BE ASSIGNED OR PERSON WILL NOT BE APPROVED OR MOVE TO NEXT STEP NOW IN SEGMENTED MODE HIRING ADMIN STILL CLICKS ON APPROVE HIS JOB IS TO CHECK THE APPLICATION AND CLICK APPROVE ON HIS APPROVE NOTHIGN GOES TO PEOPLE NOW THE APPLICATION MOVES TO HR AND hR DECIDE WHAT KIND OF COMENSATION AND WHAT KIND OF DEDUCTION WILL BE WHAT WILL BE ASSIGNED ELD TRUCK TRAILER OR COMPUTER OR ANY DEVICE WHICH WE ARE STILL WORKING ON ASSETS AND COMENSATION WE DO HAVE SMALL COMENSATION BUT THERE IS A BUG AND IT DOES NOT SHOW ANYWHERE NOT IN ONBARDING NOT IN PEOPLE. RIGH NOW PEOPLE PAGE IS OUR HR PAGE WHEN AN APPLICANT LAND IN PEOPLE PAGE IN SEGMENTED MODE IT DOES NOT SHOW IN ALL  USERS IT HAS A MENU nEW HIRE AND A CARD WAIING FOR HR HERE ANOTHER HR ADMIN DO THE REST OF THE WORK AND ONCE ADMIN CLICK APPROVE THEN IT BECOME A PART OF THE PEOPLE AND GONE FROM NEW HIRE STAYED IN ONBOARDING AS A HISTORY ANY QUESTION

---
## Owner answers, 2026-11-20 (verbatim)

> 1 THE WHOLE APPLICATION IS IN jsonAS FAR ASi belive nothing goes to database 2 role can be changed they are there to be changed on demand 3 yes 4 no delete yet 5 leave them yes this is the order i had given you clear instruction so hope no mistake

(Answers to: 1 where combined setup data lives until Approve; 2 may role be changed; 3 Segmented history shows APPROVED/locked; 4 delete Attia Amir?; 5 leave Marcus Reid and seeded people; build order a stop early Person + require role, b Combined one-click approve, c Segmented New hire + HR approve, then compensation display and assets.)

---
## Owner clarification, 2026-11-20: application type, job role, RBAC role, employment type (verbatim)

> we have these applicant types they are not roles: Driver, Dispatcher, HR, Mechanic, Payroll, Safety, Office Admin, Other

> job role is different then RBAC role and employment type is different I may hire a driver but tht drive might be an owner operatot so different rules apply for owner operator

> when application arrive admin can pick it is a company driver or owner opertor so as HR in segmented mode

(Four separate concepts: application type = which form; job role = `person_roles`; RBAC role = software access; employment type = how the person works for us, e.g. company driver or owner-operator, which decides compensation/deduction/settlement rules. The employment type is picked by the hiring admin when the application arrives (Combined) or by HR (Segmented). The compensation plan of 2026-11-20 is superseded and is to be redone.)

> compensation will have all the field admin will select which one for this hire
