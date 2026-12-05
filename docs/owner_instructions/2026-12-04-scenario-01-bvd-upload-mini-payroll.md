# Scenario 01: new BVD invoice and mini payroll view (owner, 2026-12-04)

Verbatim:

> ok we uploaded a new BVD invoice for you it will help you understand the structure all we need is pull the required info from invoice and bring it to Payroll you still have to create a mini payroll so i can see the pdf fuel tolls miles hours Trip number

## Owner answer (2026-12-04, verbatim)

> The BVD samples are on foundation/scenario-01, commit 9a0a87f. Pull the branch first:  git pull origin foundation/scenario-01
> Files:  scenario/samples/BVD_SAMPLE_990101_USD.pdf   (card 4237201, BLAIR, unit 201, USD 1,018.08)
>   scenario/samples/BVD_SAMPLE_990102_CAD.pdf   (card 4237101, ALEX, unit 101, CAD 874.28)
>   scenario/samples/BVD_SAMPLES_README.md       (what's in each, price rules: CAD "Billed" is tax-included)
>   scenario/make_bvd_samples.py                 (regenerates them)
> Owner answer: BVD issues one invoice per currency (real 838710 is all USD, 972201 all CAD) — no mixed-file work.
> Process them as two separate invoices.

## Owner answer on unit matching (2026-12-04, verbatim)

> yes rename them and atthe same time I shoould be able to rename the entire asset at will

## Owner addition (2026-12-04, verbatim, sent while working)

> inline edit once opened i can edit any field and save it
