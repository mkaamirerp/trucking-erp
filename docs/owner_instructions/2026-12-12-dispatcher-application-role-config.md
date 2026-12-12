# Owner instruction 2026-12-12 — Dispatcher version of the ONE applicant application

Saved verbatim before work started (CLAUDE.md rule). Module: onboarding applications.

---

Task: Dispatcher version of the ONE existing applicant application (no new form, no copy of the page).
Canada (Ontario) only for now.

1. One role config file (frontend + backend use the same source), e.g. APPLICATION_ROLE_FIELDS:
   for each application role: hidden sections/fields, extra fields, label replacements, required documents.
   The invite link's role picks the config. The DRIVER config = today's behaviour, unchanged.
   Backend validation must use the same config: a hidden field is never required
   (today the Dispatcher application demands a SIN with no field: fix that this way).

2. DISPATCHER config, compared with the driver application:

   Step 1 (licence upload):
   - Rename step/heading to "Driver's licence or photo ID".
   - ADD a checkbox "I don't have a driver's licence". When ticked, the licence block is replaced by:
     Type of photo ID * (Ontario Photo Card, Other provincial photo card, Passport, Permanent resident card,
     Health card with photo (Quebec)), Issued by (province or country) *, ID number *, Expiry date *,
     Front * and Back (Back not required for Passport).
   - Licence route stays the same as the driver one, but Class, Restrictions, Conditions and Height
     are NOT required for this role. Licence issuing country: Canada only.
   - "Applicant details from DL" heading -> "Applicant details from ID".

   Step 2 (personal info):
   - HIDE: Driving Experience, Company Information, Your Truck, Trailer, How you want to be paid.
   - ADD section "Dispatch experience": Years of dispatch experience (None, Less than 1, 1-2, 3-5, More than 5),
     Systems used (text).
   - Keep: Basic information (incl. SIN, label "SIN"), Contact information (Country = Canada only,
     Province), Emergency contact.
   - Pay type for this role is always company payroll (no choice shown).

   Step 3 (work history & references):
   - HIDE per employer: Equipment Operated, Subject to FMCSA?
   - Position placeholder "e.g. Dispatcher"; location label "City, province".
   - Everything else unchanged.

   Step 4 (documents):
   - HIDE: DOT Medical Certificate, MVR, Drug & Alcohol Test, PSP Report, Certificates & Training.
   - ADD: Résumé (optional).
   - Keep (optional): SIN card or letter (replaces "Social Security Card" wording), Employment verification
     (wording "T4s or verification letters"), Void cheque / direct deposit.
   - Submit checkboxes unchanged.

3. The admin review page shows only what this role's applicant was asked for (same config).

4. Check on Demo in the browser: generate a Dispatcher invite, fill it once WITH a licence and once with
   "I don't have a driver's licence" + Ontario Photo Card, submit both, open both on the review page.
   Then confirm a DRIVER invite still looks and validates exactly as before.

You are authorized to run git commit and git push. Push to main; short report: commit hash, the config
file path, the four checks (works / broken).
