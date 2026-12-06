# Dispatch-to-Payroll foundation chain with mini Payroll (2026-12-06)

Verbatim:

Our objective is to establish and verify the Dispatch chain, not complete the Payroll module.

You have permission on Demo to:

- Create new people with appropriate compensation agreements and effective dates.
- Create as many Loads and other records as necessary.
- Insert Fuel and Toll data directly into their respective tables, using dates that fall within the pay cycle.
- Adjust Demo dates in the database to avoid conflicts.

Fuel, Tolls and Assets are not the focus of this exercise. There is no need to run their parsers or rebuild their functionality.

Build a simple mini Payroll calculation for this exercise, within our agreed business rules. Reuse existing functionality wherever possible. Do not attempt to build the complete production Payroll module.

What matters is that the correct operational and financial numbers reach Payroll from Dispatch and the respective source modules.

At the end, present the paystub or owner-operator settlement statement as a wireframe in the terminal, showing earnings, loaded miles, empty miles, hours, fuel, tolls, applicable deductions, currencies and balances.

Once this foundation is established, we will test Dispatch scenarios individually, including breakdowns, handovers, cancellations, reassignments, multiple Loads and multiple Trips.

The same mini Payroll calculation will validate the financial outcome of each scenario. We should not have to revisit Payroll logic every time we test a different Dispatch scenario.

Work within our agreed business rules and Six Golden Rules. Keep the exercise simple.

Save this instruction verbatim and update the INDEX before starting.
