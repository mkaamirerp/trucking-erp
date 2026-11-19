# Assets / Fleet

Purpose:
Truck, trailer, VIN, ownership, asset history, and fleet configuration.

Status:
Documentation organization scaffold only.

Current files:
Existing files have not yet been moved or reconciled.

**Locked owner rule (2026-11-18) — fleet classification and responsibility:** The four Fleet types are `company`, `owner_operator`, `leased`, `rental`. Operating expenses (Fuel, Tolls and other truck costs) for **company, leased and rental** units are **company expenses**, regardless of who legally owns or supplies the asset. For `owner_operator` equipment, operating expenses belong to the named owner-operator settlement, including when a different hired Person drives. The driver's approved pay is separate and its cost is charged to that O/O settlement. Preserve registered/plate owner, provider, driver, Fleet classification and historical effective dates as separate facts.

**Lease/rental payment obligations — target, NOT BUILT:** Fleet must provide the approved provider and contract/arrangement to Payroll/payment management for **scheduled company lease/rental payments**. Track the real agreement's payee, amount, frequency, term, due dates and payment history and pay on time without duplication. These company obligations are separate from Fuel/Tolls operating costs, driver wages and O/O deductions. The optional provider-contact accordion in root `TODO.md` does not itself establish a payment schedule. No code or migration is authorized. See [Payroll MASTER](../payroll_settlements/MASTER.md) and [Finance MASTER](../finance_accounting/MASTER.md).

Future structure:
This folder will contain the module MASTER, TODO, verification evidence, fixtures, or UI docs where appropriate.
