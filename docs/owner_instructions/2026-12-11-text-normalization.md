# 2026-12-11 — One shared text-normalization rule for every form (from the owner)

Current version: the owner's second message, same day (sent while the first was being built; it replaces the first where they differ). The first version follows it.

## Current (second message), verbatim

````text
Task: one shared text-normalization rule for every form (owner 2026-12-11). Industry practice:
Canada Post (postal code / province), Government of Canada writing guide (address lines capitalized),
W3C (never force personal-name casing).

1. ONE file: app/services/text_normalize.py. It holds:
   a) The rules:
      - CA postal code: remove spaces/hyphens, uppercase, must match [A-Z]\d[A-Z]\d[A-Z]\d -> "A1A 1A1".
        US ZIP: 12345 or 12345-6789. The rule receives the whole row/JSON object so it can use the country
        on the same record.
      - Province/state: 2-letter code uppercase (ON). Contracts show the full name.
      - Place (city, street): if all lowercase or ALL CAPS -> capitalized words; else keep as typed.
        Ordinals stay lowercase (2nd, 21st), unit numbers as typed, abbreviations capitalized
        (St, Ave, Rd, Blvd, Cres, Dr, Hwy, PO Box), NE/NW/SE/SW/N/S/E/W uppercase.
      - Person name: if all lowercase or ALL CAPS -> capitalized words, keeping Mc/Mac (McDonald), O' (O'Neil),
        hyphen parts (Smith-Jones), and lowercase particles de, da, del, van, von, der, la, le, du when not the
        first word. Else keep as typed.
      - Company legal name, corporation legal name, DBA: trim and collapse spaces only, never change case.
      - Email: trim + lowercase. Phone: existing E.164 rule.
      - Every field: trim, collapse double spaces.
   b) FIELD_RULES: one map of model column -> rule, plus JSON key paths -> rule for
      person_applications.intake_payload (and any other JSON form data). List every existing name, address,
      postal, province and email field, in the tenant AND platform databases (platform owner profile and
      signup form included).
   c) One SQLAlchemy before_flush listener (registered once at app start) for both databases. No router,
      schema or form calls the rules directly. A new field needs only a new FIELD_RULES line.

   Listener rules:
   - Only values that actually changed are checked and normalized (for JSON: compare old vs new per key).
     An old invalid value must never block an unrelated save (e.g. a licence upload re-saving intake_payload).
   - Person-entered values that fail validation raise one error type; one global handler returns a 422 with
     the field name and message ("Enter a valid postal code (A1A 1A1)").
   - System-written values (DL barcode reads, OCR, imports) are converted when possible; if a value still
     fails, keep it as read, mark it for the applicant to fix, and never fail the upload.
   - Locked history is excluded from FIELD_RULES and the cleanup: submitted snapshots, signed agreements and
     their frozen terms, and approved or rejected applications.

2. Exceptions to close:
   - app/services/tenant_provisioning.py inserts the signup owner's people row with raw SQL, which skips the
     listener. Move it to the ORM, or call the same rules there explicitly. State which one you chose.
   - Checks that run before flush (People update "did anything change", audit old -> new) must compare and
     record the value as SAVED, not as typed. The duplicate-email check already ignores case.

3. Display: phones shown as +1 647 241 9696 on screens and in contracts.

4. Existing data: a script using the same FIELD_RULES with --dry-run (default) listing every change
   (database, table, id, field, old -> new), then --apply. Locked history excluded. Run dry-run on tenant_demo
   and the platform DB and show me the list before applying.

5. Tests for each rule: N2R0N4 -> N2R 0N4, n2r-0n4 -> N2R 0N4, kitchener -> Kitchener, KITCHENER -> Kitchener,
   McDonald stays, MCDONALD -> McDonald, o'neil -> O'Neil, "Maria DE SOUZA" -> "Maria de Souza",
   "11036696 Canada Inc" unchanged, 592 FLORENCEDALE CRES -> 592 Florencedale Cres, 21ST AVE -> 21st Ave.
   Plus: an old invalid postal code does not block a licence upload; a 9-digit US ZIP from a barcode is
   converted to 12345-6789; a locked snapshot is not changed.

6. Check on Demo in the browser: save a company profile and an application with lowercase / ALL CAPS
   values, confirm what is saved, what the audit shows, and what the agreement PDF shows.

You are authorized to run git commit and git push. Push to main; short report: commit hash, the
tenant_provisioning choice, dry-run list (counts per field), test results, the Demo check.
````

## First message (superseded where it differs), verbatim

````text
Task: one shared text-normalization rule for every form (owner 2026-12-11). Industry practice:
Canada Post (postal code / province), Government of Canada writing guide (address lines capitalized),
W3C (never force personal-name casing).

1. New app/services/text_normalize.py, used on save by every create/update path for:
   application intake, People (person + addresses), company profile, hiring terms. Rules:
   - CA postal code: remove spaces/hyphens, uppercase, must match [A-Z]\d[A-Z]\d[A-Z]\d -> "A1A 1A1";
     otherwise 422 "Enter a valid postal code (A1A 1A1)". US ZIP: 12345 or 12345-6789.
   - Province/state: store the 2-letter code uppercase (ON). Contracts show the full name.
   - City and street: if the value is all lowercase or ALL CAPS, convert to capitalized words; otherwise
     keep exactly as typed. Keep ordinals lowercase after digits (2nd, 3rd, 21st), keep unit/suite
     numbers as typed, keep common abbreviations capitalized (St, Ave, Rd, Blvd, Cres, Dr, Hwy, PO Box),
     and NE/NW/SE/SW/N/S/E/W uppercase.
   - Personal names (first, middle, last): if all lowercase or ALL CAPS, convert to capitalized words with
     these kept: Mc/Mac + capital (McDonald), O' (O'Neil), hyphen parts (Smith-Jones), lowercase particles
     de, da, del, van, von, der, la, le, du when not the first word. Otherwise keep exactly as typed.
   - Company legal name, corporation legal name, DBA: trim and collapse spaces only. Never change case.
   - Email: trim + lowercase. Phone: keep the existing E.164 rule.
   Every field: trim, collapse double spaces.
2. Display: phones shown as +1 647 241 9696 on screens and in contracts.
3. Existing data: a script with --dry-run (default) listing every value it would change (table, id,
   field, old -> new), then --apply. Run dry-run on tenant_demo and show me the list before applying.
4. Tests for each rule, including: N2R0N4 -> N2R 0N4, n2r-0n4 -> N2R 0N4, kitchener -> Kitchener,
   KITCHENER -> Kitchener, McDonald stays, MCDONALD -> McDonald, o'neil -> O'Neil, DE SOUZA -> de Souza
   (not first word: "Maria DE SOUZA" -> "Maria de Souza"), "11036696 Canada Inc" unchanged,
   592 FLORENCEDALE CRES -> 592 Florencedale Cres, "21ST AVE" -> "21st Ave".
5. Check on Demo in the browser: save a company profile and an application with lowercase/ALL CAPS
   values, and confirm what is saved and what the agreement PDF shows.

You are authorized to run git commit and git push. Push to main; short report: commit hash, dry-run
list (counts per field), test results, the Demo check.
````

## Follow-up 2026-12-11 (verbatim)

```text
Two fixes: (1) postal pattern -> ^[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z] ?\d[ABCEGHJ-NPRSTV-Z]\d$
(no D F I O Q U; no W/Z first), D6Y 1A1 must be rejected again; re-run the dry run on Demo data with it.
(2) In the agreement's address lines use the province code (Kitchener, ON N2R 0N4); full name only in sentences.
Then tell me which of the 27 GitHub vulnerabilities are new since TODO.md (one line each).
```
