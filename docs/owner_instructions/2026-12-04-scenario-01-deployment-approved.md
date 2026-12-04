# Deployment approved for Scenario 01 (owner, 2026-12-04)

Sent as pasted text, verbatim:

> Deployment approved.
>
> You may deploy the current foundation/scenario-01 branch to the running development environment.
>
> Before deploying:
>
> - Record the exact commit being deployed.
> - Preserve and tag the existing working API and frontend images for rollback.
> - Record the two existing Fleet type-check errors. Do not introduce unrelated fixes.
> - Do not merge the branch into main.
> - Do not change the database schema or reset any database.
>
> You may also stop the isolated foundation containers to free memory, but preserve their data volumes and configuration.
>
> After deployment:
>
> 1. Verify that the application starts correctly.
> 2. Verify that the existing Demo login works.
> 3. Open the saved Load draft and complete creation without manually correcting the country fields.
> 4. Confirm that the Load appears on Dispatch.
> 5. Parse and create the second Load.
> 6. Create the Toronto yard through the Fleet UI.
> 7. Continue the four Trips, yard handoffs, deliveries and PODs.
>
> Continue using the actual application screens so I can follow everything myself.
>
> If you encounter another problem, record it, establish the root cause and fix it on the foundation branch without bypassing the business workflow.
>
> Keep saving progress and evidence in the existing Foundation Scenario document.
>
> Keep it simple and stay focused on completing the entire chain through Payroll.
