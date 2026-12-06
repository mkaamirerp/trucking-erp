# Basic working Payroll module, three methods (2026-12-06)

Verbatim:

Pull the latest main. I have uploaded the approved Payroll HTML reference to:

`docs/payroll/oo-settlement-statement-v1.html`

Read this HTML and our approved Payroll MASTER and currency rules.

Build a basic working Payroll module using our existing application, supporting three compensation methods:

1. Hourly.
2. Per mile — loaded and empty miles.
3. Owner-operator on commission — CAD and USD earnings within the same pay cycle.

Follow the HTML design for Trips, gross earnings, company commission, deductions, currency conversion and final payout.

Use actual data from Dispatch, People, compensation agreements, Fuel and Tolls. Reuse existing tables and services wherever possible. Do not create duplicate systems.

You have permission to create realistic Demo records and adjust test data as previously discussed. No need to run Fuel or Toll parsers.

Test all three compensation methods through the complete Dispatch-to-Payroll chain on Demo.

At the end, present three complete statements as wireframes in the terminal, with actual calculated numbers and traceable source records.

Keep Payroll basic. Employee taxes, government reporting and other advanced features will be addressed later.

Our objective is to establish a reliable Payroll foundation so we can concentrate on Dispatch scenarios — breakdowns, handovers, cancellations, reassignments and other operational situations — without rebuilding Payroll each time.

Follow our Six Golden Rules and approved business rules. Save this instruction verbatim and update the INDEX before starting.

Work on main. Obtain approval for any required schema changes.
