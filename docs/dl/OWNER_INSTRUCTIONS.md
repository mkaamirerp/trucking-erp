# Scanner and driver licence: owner instructions

The owner's instructions, verbatim, oldest first. Append new scanner / licence instructions here; do not create
another file. Live status is in [the instruction index](../owner_instructions/INDEX.md).

---

<a id="2026-12-07-aamva-barcode-library-review"></a>

## 2026-12-07-aamva-barcode-library-review

**2026-12-07 — review aamva_barcode_library for the DL parser**

Verbatim:

> https://github.com/benhovinga/aamva_barcode_library   check this code it has so many useful things for our DL parser

---

<a id="2026-12-07-aamva-structured-parser-approved"></a>

## 2026-12-07-aamva-structured-parser-approved

**2026-12-07 — AAMVA structured parser: items 1–4 approved with conditions**

Verbatim:

> Approved items 1–4 with the following conditions:
>
> 1. Use structured AAMVA parsing with header, subfile boundaries and line-by-line field extraction. Preserve a controlled tolerant fallback, but ensure it does not silently truncate names or addresses.
>
> 2. Adopt and verify the IIN database. Correct Colorado GM to CO and Newfoundland NF to NL. Keep issuing jurisdiction separate from residential jurisdiction.
>
> 3. Parse dates according to the verified issuing country and AAMVA version. Never guess between multiple date formats. Invalid dates remain empty for manual entry.
>
> 4. Name truncation flags are informational warnings only. No identity matching, blocking or mandatory confirmation.
>
> 5. Retain the original MIT copyright and licence notice for any copied code.
>
> 6. Use the existing parser as the single source of truth for Onboarding and People. Do not create competing parsers.
>
> 7. Test HOLIDAY, SUNDAY CREEK ROAD, New York, Ontario, Quebec, Canadian and American dates, unknown issuers, different issuing and residential jurisdictions, and malformed headers.
>
> 8. Do not change OpenCV, OCR orientation, ZXing scanning, database schema or unrelated workflows.
>
> 9. Defer legacy version 1 field expansion, name suffix and REAL ID until separately approved.
>
> 10. Run targeted parser tests only, then verify on the actual Demo container and show the extracted results.
>
> Update the DL MASTER and owner instruction INDEX with the implementation status.
>
> Stop for owner acceptance.

---

<a id="2026-12-07-dl-mixed-detector-handoff"></a>

## 2026-12-07-dl-mixed-detector-handoff

**Owner instruction — consolidate DL sandbox handoff**

Verbatim owner request:

> ok save the complete last report that you gave me along with code and instruction to docs/dl remove the older docs but make sure he understand landscape and portrait

Scope: documentation and experimental code handoff only; no runtime or deployment approval. Status tracked in INDEX.md.

---

<a id="2026-12-07-dl-portrait-orientation-sandbox"></a>

## 2026-12-07-dl-portrait-orientation-sandbox

**Owner handoff — DL geometry and orientation (2026-12-07)**

Owner requests (verbatim):
> I guess what we need to do is give claude full instruction along with code to be replaced and OCR part and Logic and on the web it need to show in a Portrait so those DL boxes should be flexable to to show land or portrait with out having a fix dimension agree
>
> ok lets do this put all togeter in docs everything i gues docs DL or onboarding he can pull from there

Implementation package: [historical DL sandbox handoff](https://github.com/mkaamirerp/trucking-erp/tree/cec69ea29bc6fe504d2c921e905052a65dcc3f2d/docs/dl_parser/sandbox_2026-12-07) (superseded current handoff: [docs/dl](README.md)). Canonical DL architecture stays in [DL MASTER](MASTER.md). This is a docs-only checkpoint, not a claim of integrated runtime acceptance. Read current source before merging; do not overwrite newer changes. Orientation-only local OCR is the narrow exception to prior no-OCR direction; no identity matching, field extraction, confirmation box or external AI. No private licence photos in Git.

---

<a id="2026-12-07-last-back-dl-crop-wrong"></a>

## 2026-12-07-last-back-dl-crop-wrong

**2026-12-07 — Last back DL loaded does not crop correctly**

Verbatim:

> ok check last back DL loaded does not crop correct

---

<a id="2026-12-07-licence-orientations-final-integration"></a>

## 2026-12-07-licence-orientations-final-integration

**2026-12-07 — Driving licence: both orientations everywhere + final processing integration (saved verbatim)**

### Instruction 1

Landscape
1000 × 631 pixelsOntario, Saskatchewan

Portrait
631 × 1000 pixelsNew York vertical permit


Both must be supported everywhere we display a driving licence, including onboarding, People, compliance, licence replacement and document history. No stretching, clipping or forcing a portrait licence into a landscape box.

### Instruction 2

# Driving Licence Processing — Final Integration

### 1. Preserve the existing engine

Use the current `app/services/applicant_dl_opencv.py` as the base.

Preserve:
- Existing HSV and Canny locators.
- Four-edge confirmation.
- Perspective correction.
- Existing edge-repair logic.
- EXIF correction.
- 1544-pixel detection working copy.
- Final processing from original-resolution pixels.
- Saskatchewan full-frame fallback.

Do not redesign the existing detector.

### 2. Narrow edge-search fallback

Our first New York vertical licence failed the normal four-corner detection but succeeded when the edge-search distance was reduced to 10 pixels.

Implement a secondary 10-pixel edge-search attempt only when the normal detection path fails.

Do not change the normal search distance or existing geometry acceptance thresholds.

### 3. OCR for orientation only

Reuse the existing local Tesseract installation.

After successful card cropping and perspective correction:

1. Create a temporary grayscale image with a maximum long-side dimension of 800 pixels.
2. Test clockwise rotations of 0°, 90°, 180° and 270°.
3. Use Tesseract PSM 11.
4. Count recognized words with confidence of at least 60% and at least three alphabetic characters.
5. Select the orientation with the strongest reliable score.
6. Rotate the full-quality processed image, not the temporary OCR image.
7. If the result is uncertain or OCR is unavailable, preserve the image and allow manual rotation.

OCR is authorized strictly for orientation detection.

Do not extract, store, log or compare personal information. No external AI, identity matching or additional OCR engines.

### 4. Back of driving licence

Preserve the existing PDF417 barcode parser.

Do not introduce unnecessary OCR on the back. Barcode-based orientation may be considered separately if the existing decoder provides reliable orientation metadata.

### 5. Final image dimensions

After orientation correction:

- Landscape: 1000 × 631 pixels.
- Portrait: 631 × 1000 pixels.

Do not force the final image into landscape.

Update final image metadata after rotation.

### 6. Frontend

All driving licence preview components must support both orientations dynamically.

Remove fixed landscape aspect-ratio constraints.

Use natural image proportions, responsive sizing and `object-fit: contain`.

Never stretch or crop the processed licence for display.

Front and back previews may have different orientations.

The existing Rotate button must support 90°, 180° and 270° rotations, with the preview container automatically adapting to the resulting dimensions.

Apply this consistently to onboarding, People, licence replacement, compliance and document history.

### 7. Approved sandbox samples

Five images were processed and visually approved by the owner:

- Saskatchewan — pre-cropped specimen.
- Ontario — landscape licence on red background.
- New York — portrait licence on white background.
- New York — portrait licence photographed at an angle on wood.
- New York — upside-down portrait licence with perspective distortion.

Preserve these visual results.

### 8. Scope and acceptance

Integrate only these approved improvements. Run the five samples through the consolidated implementation and verify the actual frontend previews.

Do not run the full regression suite, redesign other modules or add unnecessary dependencies.

Stop for owner visual acceptance before further changes.

---

<a id="2026-12-07-local-ocr-investigation"></a>

## 2026-12-07-local-ocr-investigation

**2026-12-07 — Driving licence identity verification: local OCR investigation (saved verbatim)**

The owner approves investigating local OCR for reading the visible information on the front of a driving licence.

Do not use Claude Vision, OpenAI Vision or any other external AI service for driving licence extraction at this stage.

### 1. Existing infrastructure
Reuse: existing OpenCV preprocessing; existing PDF417 barcode reader; existing licence identity comparison service; existing real licence test fixtures.
Do not build a separate licence parser or duplicate the existing extraction infrastructure.

### 2. Local OCR evaluation
Investigate and benchmark: Tesseract OCR; PaddleOCR; other suitable lightweight local OCR libraries, if necessary.
For PDF documents, distinguish between embedded readable text and scanned images requiring OCR.
Everything must run locally on our server.

### 3. Required extraction fields
Initially concentrate on: first name; last name; date of birth; driving licence number.
Also report whether the following can be extracted reliably: issuing jurisdiction; licence class; issue date; expiry date; restrictions and conditions.
The immediate objective is reliable identity verification, not replacing the entire existing parser.

### 4. Image preprocessing
Reuse existing OpenCV infrastructure. Investigate whether accuracy improves with: rotation; perspective correction; cropping; contrast enhancement; glare reduction; noise reduction; grayscale conversion.
Compare original images against processed images. Do not assume preprocessing always improves OCR.

### 5. Test scenarios
Use the existing real licence fixtures. Test:
1. Front image only.
2. Back image with readable barcode.
3. Back image with unreadable barcode.
4. Matching front and back images.
5. Front and back belonging to different people.
6. Licence belonging to the wrong Person.
7. Poor-quality image.
8. Different licence layouts.
9. Scanned temporary driving licence.
Do not rely exclusively on generated barcode fixtures. Never invent missing extracted values.

### 6. Proposed verification rules
- Successfully extracted matching identity: allow.
- Clearly different identity: block.
- Different date of birth: block.
- Contradictory front and back information: block.
- Minor name variation with sufficient supporting identity evidence: manual verification.
- Identity cannot be established: block and request better images.
A written reason alone must never substitute for missing identity evidence.
Front-only uploads should be acceptable if identity can be reliably established.

### 7. Benchmark report
For each OCR engine, report: installation requirements; additional dependencies; disk space; memory; CPU requirements; processing time per licence; extraction accuracy by field; incorrect extractions; unreadable fields; licence and commercial-use requirements.
Use a side-by-side comparison of actual results. Recommend the most suitable engine based on measured performance, not advertised capabilities.
Check server disk availability before installing large OCR models. Maintain our minimum free disk requirement.

### 8. Scope
Investigation and benchmark only. No production application changes. No database migrations. No deployment. No external AI requests. No changes to original application history. No changes to authoritative People records. Do not start slice 3.
Save this instruction verbatim in the owner instructions folder and update the INDEX.
Report the results for owner review before integrating the selected OCR engine.

---

<a id="2026-12-07-ny-back-barcode-fields-browser"></a>

## 2026-12-07-ny-back-barcode-fields-browser

**2026-12-07 — NY back: barcode fields not filled in Demo browser**

Verbatim:

> I am only concern with barcode only not corners crop works perfect but does not get the fields from bar code on demo browser

---

<a id="2026-12-07-ny-image-no-barcode"></a>

## 2026-12-07-ny-image-no-barcode

**2026-12-07 — NY image uploaded has no barcode**

Verbatim:

> NY image I uploaded it does not havea bard code

---

<a id="2026-12-07-ny-sample-back-pdf417-on-demo"></a>

## 2026-12-07-ny-sample-back-pdf417-on-demo

**2026-12-07 — NY sample back: PDF417 read on Demo**

Verbatim:

> ok use this i mage back for on demo to see if our parser extract the information with pdf417  Pull main (1a846a5 or later). Test image: tests/fixtures/dl/specimen/ny_dmv_sample_back.png

---

<a id="2026-12-07-parser-warnings-cleanup-deploy"></a>

## 2026-12-07-parser-warnings-cleanup-deploy

**2026-12-07 — Parser follow-up: cleanup, two checks, warnings on screen, deploy**

Verbatim:

> 1. Approved cleanup of applications 418–427 and their exact associated test-created tokens and outbox events only. Verify ownership before deletion. Do not touch genuine Demo records.
>
> 2. Check two remaining parser concerns:
> - Incorrect subfile lengths must not silently truncate the last field.
> - Issuing country and residential country are independent. Verify whether a difference should prevent date parsing.
>
> 3. Show parser warnings on the existing Onboarding and People licence screens. Informational only. No checkbox, blocking, identity matching or additional approval step.
>
> 4. Deploy to Demo and let me verify through the browser.
>
> 5. Record the existing onboarding test cleanup problem in TODO.md for later. Do not fix the entire test suite now.
>
> Targeted tests only. No unrelated changes. Stop for my visual acceptance.

---

<a id="2026-12-08-dev-lab-no-signin"></a>

## 2026-12-08-dev-lab-no-signin

**2026-12-08 — Dev lab page without sign-in**

Verbatim:

> I need someting where i dont have to signin

Context: follows 2026-12-08-temp-results-page-on-demo.md (the page needed a Demo admin sign-in).

Follow-up (same day), verbatim:

> its ok as long aas they only see this page what you can do it out in code on it [access code removed: not kept in git; stored only in <storage>/_devlab/.code on Demo]

Read as: no sign-in; protect the page with the access code the owner gave (kept on Demo storage, not in git); a
visitor reaches only this page.

---

<a id="2026-12-08-dev-lab-on-ec2-host"></a>

## 2026-12-08-dev-lab-on-ec2-host

**2026-12-08 — Dev lab page on the EC2 host instead of the Demo container**

Verbatim (owner messages, same day):

> why cant you you just craete a page could be a simple page on a ec2 server rather in demo container

> hello use ec2 /home igues

Context: Claude and GPT web tools could not open the Demo dev-lab page (certificate chain ends at Let's Encrypt
Root YE, which many tool trust stores do not have yet). Approved: a standalone simple page on the EC2 host,
files under /home/admin, outside Docker.

---

<a id="2026-12-08-dl-back-brightness-experiment"></a>

## 2026-12-08-dl-back-brightness-experiment

**2026-12-08 — Brightness / gamma experiment on app 416 back (IMG_8820.jpg)**

Verbatim:

> Before implementing option A or B, perform this controlled experiment on IMG_8820.jpg from application 416.
>
> Keep the existing OpenCV engine and all detection thresholds unchanged.
>
> Use the existing 1544-pixel detection copy and test:
>
> 1. Original brightness — baseline.
> 2. Brightness reduced to 80%.
> 3. Brightness reduced to 60%.
> 4. Brightness reduced to 40%.
> 5. Gamma correction.
>
> Apply adjustments before HSV conversion and corner detection.
>
> Once corners are confirmed, transfer their coordinates to the untouched original image and perform the existing perspective correction.
>
> For each trial, show:
> - Detection working image.
> - Detected four corners.
> - Actual final crop.
> - Detected ratio.
> - Confirmed card area percentage.
> - Detection method.
>
> Do not modify production code, save changes to the application, or deploy anything. Temporary experiment only.
>
> Show me the actual images, not just a report.

---

<a id="2026-12-08-dl-v3-mixed-detector-implement"></a>

## 2026-12-08-dl-v3-mixed-detector-implement

**Owner instruction 2026-12-08: implement the V3 mixed DL detector from the docs/dl handoff**

Status: see INDEX.md. Verbatim:

> Read the complete new DL handoff under `docs/dl/`.
>
> Start with:
> - `docs/dl/README.md`
> - `docs/dl/INTEGRATION.md`
> - `docs/dl/code/run.py`
> - `docs/dl/code/rank.py`
> - `docs/dl/code/refine2.py`
> - `docs/dl/code/refine3.py`
> - `docs/dl/results.json`
>
> Commit: `a84a8024`
>
> GPT performed extensive sandbox experiments and achieved 20/20 successful geometry tests, with an average boundary overlap of 97.46%.
>
> Study and reproduce the actual experimental code. Do not start another investigation from scratch or invent a different solution.
>
> **Mandatory requirements:**
>
> 1. Keep the 1544-pixel detection working copy unchanged.
> 2. Preserve the original source image and use its pixels for the final perspective correction.
> 3. Follow the successful mixed detection, boundary scoring and angular refinement approach.
> 4. Do not introduce global brightness or gamma correction.
> 5. Protect all previously successful licence photographs, especially IMG_6446.
> 6. Preserve existing front OCR orientation and back PDF417 processing.
> 7. Support both landscape (1000 × 631) and portrait (631 × 1000).
> 8. Ensure every licence preview adapts to the actual image orientation without stretching or clipping.
> 9. Preserve manual rotation functionality.
> 10. No new dependencies, database changes or unrelated modifications.
> 11. Use the targeted licence image test battery. Show actual before-and-after images, detection accuracy and processing times.
> 12. Pay particular attention to false-positive rectangles and the experimental full-frame selection rule.
> 13. Do not commit private licence photographs to GitHub.
> 14. Update the existing `docs/lab/index.html` with permitted comparison results.
> 15. Report the implementation and verification results before deployment.
>
> Do not mark the task complete based solely on automated test results. Actual visual cropping quality, portrait and landscape orientation, and barcode functionality must be verified.
>
> All experimental code, parameters, results and detailed instructions are already saved in the repository. Use them.

---

<a id="2026-12-08-outside-edge-check-experiment"></a>

## 2026-12-08-outside-edge-check-experiment

**2026-12-08 — Outside-edge check experiment (IMG_8820)**

Claude's question: "Do you want me to test that outside-edge check on IMG_8820 the same way, as an experiment only,
with no production change? Its results would go on the same two pages: the Demo page and docs/lab."

Owner answer, verbatim:

> yes

Scope: experiment only; no production change; results on the Demo dev-lab page and docs/lab/index.html (redacted).

---

<a id="2026-12-08-temp-results-page-on-demo"></a>

## 2026-12-08-temp-results-page-on-demo

**2026-12-08 — Temporary results page on Demo with upload**

Verbatim:

> what I want you to do is crete a tem page on demo give me the link uoload your result there i go nd check same place you can have a upload to your flder of choice if you need an image or a file i can upload it there

Context: follows 2026-12-08-dl-back-brightness-experiment.md (results = the IMG_8820 brightness/gamma trial images).

---

<a id="2026-12-08-use-demo-page-and-docs-lab"></a>

## 2026-12-08-use-demo-page-and-docs-lab

**2026-12-08 — Use the Demo page, remove the EC2 lab, also put results in docs/lab**

Verbatim:

> ok lets do this use theis page that you created first remove the lab one please and just as you you show results to me in a page same time upload them to git docs/lab push only that

Read as: 1) keep the Demo dev-lab page (https://demo.truckerp.me/api/v1/dev-lab/); 2) remove the EC2 lab page
(/home/admin/devlab); 3) whenever results go on the page, also commit the same files to docs/lab and push.

Follow-up (same day), verbatim:

> yes images too and just like a page toy created for me i think html page should work fine use this only page to update do not craete new html each tome

Read as: push the result images to docs/lab with the licence number and barcodes blacked out (the option Claude
asked about; repo is public); one HTML page docs/lab/index.html like the Demo page, updated in place every time,
never a new HTML file per result.

---

<a id="2026-12-08-v3-complete-engine-replacement"></a>

## 2026-12-08-v3-complete-engine-replacement

**2026-12-08 — Owner decision: complete V3 detection engine replacement (verbatim)**

**Owner decision — Complete V3 detection engine replacement**

I do not approve the restricted V3 implementation that only corrects IMG_8820.

The purpose of developing V3 was to replace the limitations of our Ontario-based detection algorithm and support licences from different jurisdictions, backgrounds and lighting conditions.

Implement V3 as the complete primary geometry detection engine.

1. V3 must run independently on every licence photograph.
2. Remove the requirement for the existing HSV/Canny engine to find a rectangle first.
3. Remove the 80% enclosure requirement.
4. Remove the 1.3-times enlargement requirement.
5. Remove the requirement that the existing engine must report weak edges before V3 can run.
6. Follow the actual V3 sandbox code saved under `docs/dl/code/`.
7. Preserve the 1544-pixel detection resolution.
8. Preserve original-pixel perspective correction.
9. Do not introduce brightness or gamma correction.
10. Preserve landscape 1000 × 631 and portrait 631 × 1000.
11. Preserve existing OCR orientation, manual rotation, flexible previews, PDF417 decoding and AAMVA parsing.
12. Retain the old detector behind a rollback switch only. It must not control or influence V3 candidate selection.
13. Investigate and resolve the false-positive face-photo rectangle without disabling independent V3 detection.
14. Investigate the full-frame false-positive problem. Do not accept an image solely because its aspect ratio resembles a licence.
15. Run the complete available photograph battery through V3 independently, including negative tests.
16. Provide actual before-and-after crops, processing times, orientation results and barcode results.
17. Do not sacrifice previously working photographs to make new photographs pass.
18. Save this instruction in the owner instructions folder and update the DL documentation accordingly.

The old engine is the regression benchmark and rollback option, not the primary detector.

Do not limit V3 to fixing one photograph. If V3 has weaknesses, investigate and improve V3 itself.

No database changes, new dependencies or unrelated modifications. Report the complete results before deployment.

---

<a id="2026-12-09-v3-card-ratio-edge-search"></a>

## 2026-12-09-v3-card-ratio-edge-search

**Owner instruction 2026-12-09 — card-ratio edge search in V3**

Verbatim:

> OK can you introduce that in V3

Context: follows the owner's question "back of DL the bottom part is being cut off a littl can you tell why" and the
suggested fix: "when the box's ratio is noticeably off 1.586, search outward on the short side for the faint real edge,
and use it only if one is actually there."

---

<a id="2026-12-10-dl-back-orientation-ocr"></a>

## 2026-12-10-dl-back-orientation-ocr

**2026-12-10 — Licence back: use OCR to find which side is up**

Verbatim:

> lisense 6 back ocr did not do a right job to find which side is up

Claude proposed: "Should I use OCR to turn licence backs the right way up, and put that change on Demo?"

> yes there are 100 of license form north america there is no hard rule for ontario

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
