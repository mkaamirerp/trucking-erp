# 2026-12-11 — Deploy the optimized combined scanner (runs 3–6) to Demo for owner testing

Verbatim:

> I authorize deployment of the optimized combined scanner (runs 3–6) to Demo only for my personal testing.
>
> Before deployment:
>
> 1. Commit the current working version and record the exact rollback commit.
> 2. Commit the optimized version separately.
> 3. Preserve the existing V3 mathematical foundation.
> 4. Do not include staged detection, half-size detection or experimental outer-box changes.
> 5. Prepare and verify a rollback procedure before deploying.
> 6. Do not make any database or schema changes.
> 7. Do not deploy to production.
>
> After deployment, verify that Demo is running the correct version and that the normal licence upload workflow works.
>
> Tell me when Demo is ready. I will personally test speed, cropping, orientation and image quality.
>
> If I am not comfortable with the results, we will immediately roll back to the previous Demo version.
>
> This is a temporary test deployment, not final approval of the optimized scanner.

---

## Rollback point (recorded before any change)

- Git commit: `061fa2e5` (working tree was clean). Scanner code is the same as `b8793698`, which Demo is running.
- Demo API image: `sha256:e531b6c77c86…`, to be tagged `trucking_erp-truckerp-api:pre-scanopt-1211`.

---

## Addition (same day), verbatim

> at the same time where I uoload can also have a timer
