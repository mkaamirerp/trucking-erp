# Scenario 01 must be a real end-to-end run (owner, 2026-12-04)

Sent as pasted text, verbatim:

> Important clarification regarding Foundation Scenario 01:
>
> I want a real end-to-end operational test in an isolated Docker environment running the actual TruckERP application.
>
> This is not a pytest exercise.
>
> - Run the actual frontend, backend and PostgreSQL containers.
> - Use a separate development database.
> - Complete actual driver onboarding and approval.
> - Create the trucks and trailers through the application.
> - Upload and parse actual rate confirmation documents.
> - Create the Loads and verify they appear on Dispatch.
> - Assign drivers and equipment through the actual UI.
> - Execute pickup, yard handoff, onward transportation and delivery.
> - Upload and approve POD documents.
> - Process actual sample fuel and toll documents through their respective modules.
> - Run Payroll through the application.
> - Generate and inspect both pay statements.
>
> Verify the resulting database records at every important stage.
>
> No mocked APIs, artificial payroll entries, direct SQL insertion to bypass business workflows or hard-coded calculations to make the scenario pass.
>
> If something fails, identify why. Do not bypass the failure.
>
> Pytest and automated regression tests can supplement this exercise later, but they are not a substitute for demonstrating the complete working application.
>
> Use the separate foundation branch and isolated containers so the existing TruckERP application and database remain untouched.
>
> I want to be able to log in myself, inspect the two Loads, follow their complete history and open the resulting Payroll statements.
