# Owner answers: owner-operator pay currency (2026-12-06)

Reply to the questions raised on 2026-12-06-owner-operator-pay-currency.md. The pasted text is dated 2026-12-05 by the owner.

Verbatim:

Owner answers 2026-12-05 — owner-operator pay currency (reply to your 10 questions + 2 gaps)

1. Per mile: always paid in the COMPANY's country currency (CAD for a Canadian
   company), whatever the broker paid. Applies to Driver Inc. and to per-mile
   owner-operators (power only, no trailer). Only COMMISSION follows the broker's
   currency on each load.
2. Exchange rate: the company's OWN BANK rate, typed in by payroll on each pay
   run, saved with that pay run and never recalculated. The statement does NOT
   show the rate; it shows each converted charge in both currencies, e.g.
   "Tolls USD 359.25 = CAD 502.95".
3. Bank spread: none — it is the bank's real rate.
4. Reverse case: yes, conversion works both ways (USD charge vs CAD earnings
   and CAD charge vs USD earnings).
5. Shortfall: already in Payroll MASTER (outstanding balance carried to the next
   settlement). It stays in its ORIGINAL currency and is converted only when
   actually taken from the other currency, at that pay run's bank rate.
6. Two positive balances: two payments, one USD and one CAD, no conversion.
7. Insurance, ELD, parking, escrow: each line gets its currency in the agreement
   at hiring; taken from the same currency first, converted only for a shortfall.
8. Customer rate: always the same currency as the broker rate — one currency per
   load. The RC parser reads the currency from the rate confirmation (e.g. TQL,
   Armstrong show USD) and fills a CAD/USD dropdown next to the rate. The
   operator can change it (AI can be wrong or miss it). If not found, the
   dropdown is left empty for the operator to pick — the load is NOT blocked.
9. Drivers (company or hired by an owner-operator) see only their miles/hours
   and pay in the company's currency — never currencies, conversions or rates.
   Converting the hired driver's cost against the truck owner's balance happens
   only on the owner-operator's statement, same as fuel and tolls.
10. Driver Inc.: paid in the company's currency (see 1).

Gap 1 — Company currency: no silent USD default. The owner must confirm the
   company currency before the first pay run.
Gap 2 — Tolls: default USD (Bestpass and every US agency, including the
   Lewiston–Queenston bridge into Canada). Only 407 ETR is CAD. Set once per
   toll source in its import profile; no guessing, no holding.
   Fuel fixed discount: applied on EACH fuel line in that line's own currency
   and unit (USD line → USD per gallon, CAD line → CAD per litre), never on the
   invoice total.

Write these into Payroll MASTER (and Load/Trip MASTER for the RC currency
dropdown, Tolls MASTER for toll currency, Fuel MASTER for the discount).
Delete any older text that says otherwise — one logic only.
Docs only for now: no code changes until the owner says so.
Save this verbatim under docs/owner_instructions/ with an INDEX row first.
Commit and push to main. You are authorized to run git commit and git push.
End with one short report and the commit hash.
