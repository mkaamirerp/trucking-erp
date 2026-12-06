# Final currency rules by worker type (2026-12-06)

Verbatim:

1. Company Driver (Employee)
- Hourly or mileage compensation in CAD for a Canadian company.
- No fuel deductions.
- No toll deductions.
- No ELD deductions.
- The currency in which the company pays its suppliers is irrelevant to the driver.
2. Driver Inc. (Incorporated Driver)
Everything on the driver's statement is in the company's currency — CAD for a Canadian company.

For example:
Description    Company's actual expense    Driver Inc. charge
ELD    USD $25.00    CAD $35.00 fixed
Fuel    USD $400.00    Converted to CAD
Tolls    USD $50.00    Converted to CAD
Mileage earnings    —    CAD

If the agreed ELD charge is CAD $35, it remains CAD $35 regardless of what the company pays its ELD provider.

Payroll handles any necessary currency conversion internally. Driver Inc. only sees Canadian dollar earnings and deductions.
3. Owner-Operator on Commission
No earnings currency needs to be specified in the compensation agreement. The agreement defines the commission percentage, not the currency.

For example, with a 7% company commission:
Description    CAD    USD
Load 1 revenue    $2,000    —
Load 2 revenue    —    $3,000
Company commission    −$140    −$210
Owner-operator earnings    $1,860    $2,790

The currency comes directly from the Load, as established by the rate confirmation.

Fuel, tolls and other applicable deductions are handled in their respective currencies. Conversion occurs when necessary, according to our agreed currency rules.
4. Final currency rules
Rule    Company Driver    Driver Inc.    OO per mile    OO commission
Earnings currency    Company    Company    Company    Load
Fuel deductions    No    If applicable    If applicable    If applicable
Toll deductions    No    If applicable    If applicable    If applicable
ELD deductions    No    If agreed    If agreed    If agreed
Dual-currency statement    No    No    Yes, if applicable    Yes
Earnings currency required in compensation agreement    No    No    No    No

Currency is determined by the business rules, not by a currency selector in the compensation agreement for earnings.

Fixed deductions and earnings are separate matters. We should preserve that distinction in the implementation.
