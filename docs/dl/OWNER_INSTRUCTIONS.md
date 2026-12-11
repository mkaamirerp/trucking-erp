# Scanner and driver licence: owner instructions

The owner's instructions, verbatim, oldest first. Append new scanner / licence instructions here; do not create
another file. Live status is in [the instruction index](../owner_instructions/INDEX.md).

---

<a id="2026-12-10-universal-scanner-two-profiles"></a>

## 2026-12-10-universal-scanner-two-profiles

**Owner instruction 2026-12-10 — universal scanning engine, DL and Document profiles**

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

### Owner answers 2026-12-10, verbatim

Paper crop:

> Implement automatic document boundary detection with manual corner adjustment as a fallback.1. Reuse the existing DL detection infrastructure wherever applicable, without changing the approved DL behavior.2. Extend boundary detection for paper documents without enforcing the driving licence aspect ratio.3. Detect the four document corners automatically.4. Evaluate detection confidence and edge alignment.5. If confidence is high, automatically crop and straighten the document.6. If confidence is low, display the detected corners and allow the user to adjust them.7. Allow the user to skip cropping or recrop the document.8. Apply the approved V4 color enhancement after cropping and perspective correction.9. Preserve the original photograph at all times.10. Test automatic detection on PODs, BOLs, receipts and certificates before enabling it on Demo.One shared scanning engine with two processing profiles. Do not build a completely separate paper scanning engine or modify the approved V4 enhancement algorithm.

Demo: "Show me pictures first (Recommended)" — nothing changes on Demo until the owner has looked at the comparisons and said yes.

### Follow-up 2026-12-10 — temporary review page, verbatim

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

---

<a id="2026-12-10-dl-back-orientation-ocr"></a>

## 2026-12-10-dl-back-orientation-ocr

**2026-12-10 — Licence back: use OCR to find which side is up**

Verbatim:

> lisense 6 back ocr did not do a right job to find which side is up

Claude proposed: "Should I use OCR to turn licence backs the right way up, and put that change on Demo?"

> yes there are 100 of license form north america there is no hard rule for ontario

---

<a id="2026-12-10-scanner-speed-investigation"></a>

## 2026-12-10-scanner-speed-investigation

**2026-12-10 — Scanner speed: investigate before changing anything**

Verbatim:

> There is another regression: scanner processing was noticeably faster before our three-day sandbox experiments and subsequent V3 implementation.
>
> Investigate performance using Git history.
>
> Compare three versions:
> - Original fast scanner before the sandbox changes.
> - Current Demo V3 scanner.
> - New universal scanner.
>
> Use identical original photographs, identical hardware and identical image resolutions.
>
> Measure each processing stage separately in milliseconds, including upload, decoding, preprocessing, corner detection, corner refinement, perspective correction, enhancement, OCR and preview generation.
>
> Check for duplicate processing, unnecessary loops, repeated resizing, multiple perspective transformations and redundant API calls.
>
> Identify the exact commit and processing stage responsible for the slowdown.
>
> Do not reduce image quality or remove working detection logic just to improve speed.
>
> Report the findings before making performance changes.

---

<a id="2026-12-10-scanner-performance-optimization"></a>

## 2026-12-10-scanner-performance-optimization

**2026-12-10 — Scanner performance optimization (separate container, no Demo deploy without approval)**

Verbatim:

> Proceed with performance optimization in a separate container.
>
> 1. Decode the image once and eliminate unnecessary temporary file reads and writes.
> 2. Eliminate duplicate perspective transformations.
> 3. Benchmark parallel OCR and parallel corner detection separately. Check CPU contention and concurrent user performance.
> 4. Instrument all 90 detection methods. Record which methods contribute successful candidates, their execution order, individual processing time and duplicate candidates.
> 5. Investigate staged detection with early acceptance only after reliable mathematical boundary validation. Preserve all existing detection methods as fallbacks.
> 6. Investigate lightweight orientation detection instead of performing four full OCR reads on every licence.
> 7. Investigate the larger outer box replacement rule. Explain its original purpose and why it overrides a correctly detected card.
> 8. Evaluate secondary mathematical validation, including perspective-aware aspect ratio, edge alignment and boundary completeness, before allowing candidate replacement.
> 9. Do not tune the algorithm specifically for licences 8, 10, 14 or 18.
> 10. Compare all 20 original photographs before and after every optimization. Report visual quality, cropping accuracy, orientation and processing time.
> 11. Distinguish PASS, REVIEW and genuine FAIL.
> 12. Do not deploy these optimizations to Demo until I approve.
>
> Our objective is to recover the original processing speed while retaining or improving V3 accuracy. Do not assume that 3.5 seconds is the lowest achievable processing time.

---

<a id="2026-12-10-scanner-eliminate-unnecessary-work"></a>

## 2026-12-10-scanner-eliminate-unnecessary-work

**2026-12-10 — Scanner speed: keep V3, eliminate unnecessary work (follows 2026-12-10-scanner-performance-optimization)**

Verbatim:

> The scanner is now taking approximately 7 seconds in actual Demo usage, compared with 1.9 seconds before V3.
>
> Our V3 improvements are primarily mathematical calculations and OpenCV operations. Your profiling confirms that mathematical refinement added only 57 ms. Therefore, do not remove or compromise our mathematical improvements to gain speed.
>
> Investigate the implementation itself:
>
> 1. Why are we generating 90 detection variations for every photograph?
> 2. How many variations produce duplicate or nearly identical candidates?
> 3. Are we repeatedly scoring and refining the same boundaries?
> 4. Are we repeating preprocessing operations that could be calculated once and reused?
> 5. Are there unnecessary Python loops that could be vectorized with NumPy?
> 6. Are we performing operations on full-resolution images when smaller images would provide equivalent results?
> 7. Why are we performing four complete OCR passes just to determine orientation? Investigate lightweight orientation detection. At minimum, when geometry reliably establishes landscape orientation, eliminate the unnecessary 90° and 270° OCR passes.
> 8. Can we reuse the orientation OCR results for licence parsing instead of running OCR again?
> 9. Can we execute detection methods progressively, retaining all 90 methods as fallbacks for difficult photographs?
> 10. Can we deduplicate candidates before expensive scoring and refinement?
>
> Do not simply parallelize unnecessary work. First eliminate unnecessary work, then investigate parallel processing.
>
> Our target is under two seconds for normal photographs, with additional processing reserved for difficult photographs.
>
> Preserve V3's mathematical foundation and image quality. Benchmark every optimization independently against the same 20 original photographs. Report actual timings, accuracy and any regressions.
>
> Do not deploy until approved.

 we have to find a solution with in we are not going back to the old one

---

<a id="2026-12-10-scanner-finish-benchmarks"></a>

## 2026-12-10-scanner-finish-benchmarks

**2026-12-10 — Scanner speed: finish the benchmarks, report, change nothing more**

Verbatim:

> Excellent findings. This confirms that the problem is largely redundant processing rather than V3's mathematical complexity.
>
> 1. Refining the same boundary 40 times is unnecessary. Deduplicate candidates before refinement, while preserving genuinely different boundaries.
> 2. If five of the 90 detection methods cover all successful direct detections, prioritize those five. Retain the remaining 85 as progressive fallbacks.
> 3. For OCR orientation, use early acceptance when confidence is sufficiently high. Ensure word count alone does not incorrectly accept an upside-down or sideways licence.
> 4. Eliminate duplicate decoding and perspective correction.
> 5. Preserve all V3 mathematical improvements and existing detection capabilities.
> 6. Measure the combined improvements after benchmarking each optimization independently.
> 7. Report minimum, median, maximum and per-photo processing times, not just averages.
> 8. Compare the final crops and orientation against the baseline for all 20 photographs.
> 9. Measure actual end-to-end preview time as well as server processing time.
>
> Eliminating redundant refinement and OCR alone could potentially save approximately 2.3 seconds, even before progressive detection improvements.
>
> Our objective remains under two seconds for normal photographs, with additional processing permitted for difficult ones.
>
> Finish the current benchmarks. Do not introduce additional changes or deploy to Demo until we review the results.

---

<a id="2026-12-11-deploy-optimized-scanner-demo"></a>

## 2026-12-11-deploy-optimized-scanner-demo

**2026-12-11 — Deploy the optimized combined scanner (runs 3–6) to Demo for owner testing**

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

### Rollback point (recorded before any change)

- Git commit: `061fa2e5` (working tree was clean). Scanner code is the same as `b8793698`, which Demo is running.
- Demo API image: `sha256:e531b6c77c86…`, to be tagged `trucking_erp-truckerp-api:pre-scanopt-1211`.

---

### Addition (same day), verbatim

> at the same time where I uoload can also have a timer
