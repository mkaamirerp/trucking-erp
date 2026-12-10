# Owner instruction 2026-12-10 — universal scanning engine, DL and Document profiles

Pasted by the owner, verbatim, followed by their own words "read carefully if not sure ask a question".

> Fetch the `scanner-profile-handover` branch from GitHub.
>
> Read these two files completely:
>
> - `docs/dl/SCANNER_IMPLEMENTATION_HANDOVER.md`
> - `docs/dl/reference_profiles.py`
>
> Implement the universal scanning engine according to the documented owner-approved architecture.
>
> One engine, two processing profiles: DL and Document. The calling upload field determines which profile to use.
>
> Preserve the existing DL corner-detection foundation. Use the approved V4 color enhancement for paper documents. Verify the Ontario enhancement selection before enabling it by default.
>
> Use the supplied reference algorithms rather than inventing replacements. Perform actual container testing and provide visual comparisons.
>
> Do not deploy to production without approval.

Handover files: branch `origin/scanner-profile-handover` (commits 1ea7ad55, 3f40ca95).

## Owner answers 2026-12-10, verbatim

Paper crop:

> Implement automatic document boundary detection with manual corner adjustment as a fallback.1. Reuse the existing DL detection infrastructure wherever applicable, without changing the approved DL behavior.2. Extend boundary detection for paper documents without enforcing the driving licence aspect ratio.3. Detect the four document corners automatically.4. Evaluate detection confidence and edge alignment.5. If confidence is high, automatically crop and straighten the document.6. If confidence is low, display the detected corners and allow the user to adjust them.7. Allow the user to skip cropping or recrop the document.8. Apply the approved V4 color enhancement after cropping and perspective correction.9. Preserve the original photograph at all times.10. Test automatic detection on PODs, BOLs, receipts and certificates before enabling it on Demo.One shared scanning engine with two processing profiles. Do not build a completely separate paper scanning engine or modify the approved V4 enhancement algorithm.

Demo: "Show me pictures first (Recommended)" — nothing changes on Demo until the owner has looked at the comparisons and said yes.

## Follow-up 2026-12-10 — temporary review page, verbatim

"use a temp page to show me the results", with:

> Yes, put the comparison pictures on the temporary results page.
>
> 1. Show all three PODs with original, detected corners, cropped image and V4 enhanced image side by side.
> 2. Show all 20 driving licences with the existing result and proposed enhancement.
> 3. Show both Ontario enhancement choices so I can select the final version.
> 4. Separately investigate why licence photos 10 and 18 fail. Do not change the existing DL algorithm yet.
> 5. Keep the current conservative paper detection confidence threshold.
> 6. Protect the results page behind Demo admin authentication because the images contain personal information. Do not expose them through public URLs.
> 7. Commit the scanner code and test report to the development branch so the work is preserved.
> 8. Do not deploy the scanner into the actual Demo application yet.
> 9. Record the 12 test applications and 23 tokens for subsequent cleanup.
>
> I want to review the pictures before approving integration.
