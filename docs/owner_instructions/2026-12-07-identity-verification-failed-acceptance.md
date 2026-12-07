# 2026-12-07 — Identity verification FAILED owner acceptance (saved verbatim)

STOP. The owner tested the actual People licence renewal screen and reports that it still does not detect another person's uploaded driving licence.

Identity verification has FAILED owner acceptance.

Investigate the actual browser workflow, not just the API or synthetic barcode tests.

1. Check whether the parser extracts the first name, last name and date of birth from the uploaded licence.
2. Check whether those extracted values reach the identity comparison service.
3. Check whether the frontend displays the comparison.
4. Check whether the backend refuses the replacement when the identity differs.
5. Investigate whether uploading only the front image or an unreadable barcode bypasses identity detection.
6. Investigate reuse of the existing AI extraction infrastructure to read identity from the visible licence information when barcode extraction fails.
7. Verify that the front and back belong to the same person.

A wrong licence must not be accepted simply because the parser failed to extract its identity.

Do not report this as fixed based on synthetic barcode tests alone.

Reproduce the owner's issue, identify the root cause and report it before implementing another speculative fix.

Do not start slice 3.
