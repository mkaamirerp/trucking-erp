# Driver Licence (DL) Parser — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** DL Parser extracts candidate credential data only; People/People & HR retain authoritative identity, qualification and approval decisions. Confirmed changes must use owning service with tenant and sensitive-field authorization, preserve submitted evidence and avoid independent credential copies.



**Status:** Completed module. Checked against code on `people-slice-1` (2026-11-16). Canonical specification in `docs/dl/`; historical reports and owner decisions are supporting evidence, not competing specifications.

**Scope:** licence image capture, cropping, deskewing, PDF417 decoding, field extraction, validation, confirmation and image retention. DL Parser is a **component of Onboarding**, not a separate app module; the onboarding workflow (applications, approvals, applicant documents, hand-off to People) is owned by the Onboarding MASTER ([`../application_onboarding/MASTER.md`](../application_onboarding/MASTER.md)), which references this file instead of repeating it. Licences are stored as `person_credentials` ([`../people/MASTER.md`](../people/MASTER.md)). Test fixture rules: `tests/fixtures/dl/README.md` (real licence photos never go in the repo).

---

## 1. Flow

```text
Applicant picks / takes a photo (front, back)
  → browser: EXIF-aware decode, long side ≤ 2400 px, never upscale, JPEG 0.92   (normalizeDlUpload.ts)
  → POST /api/v1/driver-onboarding/applicant/application/dl-upload
  → server keeps that image as the source ("original")
  → OpenCV finds and confirms the card → warps to 1000×631 → stored separately (enh_file_id)
  → preview → applicant confirms ("Use This Photo")
  → BACK: PDF417 barcode → AAMVA fields → fill the application
```

Code: `applicant_dl_preprocess.py` (orchestrator), `applicant_dl_opencv.py` (geometry, `PREPROCESS_VERSION = "2026-08-29-hsv-canny-rough-v1"`), `applicant_dl_pdf417.py` (decode order), `dl_pdf417.py` (AAMVA field parsing), `routers/driver_onboarding.py`; web `DLUploadStep.tsx`, `DlCapturePage.tsx`, `normalizeDlUpload.ts`, `applicantDlConfirm.ts`, `dlCaptureHandoff.ts`.

---

## 2. Three scales (frozen — do not collapse)

| Scale | Job |
|---|---|
| **2400** | Browser upload / stored source ceiling (`DL_UPLOAD_MAX_LONG_SIDE`) |
| **1544** | Temporary OpenCV **detection** copy only (`WORKING_COPY_MAX_SIDE`); never stored, never the pixel source |
| **1000×631 or 631×1000** | Final confirmed card after reading orientation |

**Geometry may come from the 1544 copy; pixels never do.** Corners are mapped back and the warp is cut from the source pixels (this fixed a real PDF417 regression). Do not change 1544 without rerunning the full DL battery (incl. private IMG6446) — direct 2400 failed IMG6446 and was slower.

---

## 3. Card detection (OpenCV)

> **Historical checkpoint — 2026-12-08 (built, not yet deployed at that date):** the primary engine is the V3 mixed detector (`applicant_dl_mixed.detect_card`), run on every photo without the engine below; see [docs/dl/README.md section 7](README.md#7-production-integration-v3-as-the-primary-engine-built-2026-12-08-not-deployed-awaiting-owner-review). The text below describes the old HSV/Canny engine, now the rollback switch (`DL_GEOMETRY_ENGINE=legacy`) and regression benchmark. At that checkpoint Demo still ran the old engine. The owner instruction index records V3 deployment on 2026-12-09; see the later Demo trial section below.

- Tries the image at 0 / 90 / 180 / 270 to find card geometry (not reading direction).
- Rough locators in order: **HSV** (scene-adaptive background masks; guarded close-up mode) → **Canny** external contours if HSV fails. Canny only proposes a location; it is not a second crop engine.
- **Four-edge confirmer is the only acceptance authority**: all four fitted edges (Sobel → RANSAC → fitLine), valid intersections, card ratio 1.25–1.95, max angle error 20°, edge inliers ≥ 50 (close-up ≥ 80; polygon ≤ 0.65 normal / ≤ 0.98 close-up). A rectangle that is the photo border (within 8 px on all sides) is rejected.
- **Success** → `PROCESSED`, separate 1000×631 image. **Failure** → `FAILED`, keep the original, show it, offer retry. **Never** a guessed crop, rough-box crop, letterboxed "fake success", relaxed back-side thresholds, or manual corner picking.
- Frozen numbers (change only with evidence and the full battery): gradient 25, RANSAC 4.5 px / 400 iterations / seed 123, inliers 50 / 80, ratio 1.25–1.95, angle 20°, polygon 0.65 / 0.98.
- Regression battery expectation: IMG_6446 and ed3411 PASS via Canny; IMG_8788, IMG_9083, 03_magenta, 04_dark, 05_wood, IMG_9084, closeup_8EF4, closeup_59a5 PASS via HSV; **IMG_8789 FAIL** (honest failure — do not lower thresholds for it).

---

## 4. Which way is up

- **FRONT:** no automatic 180° flip. The applicant sees the processed crop, can **Rotate** in 90° steps, and confirm; the server bakes `rotate_cw_deg` (0/90/180/270) into the pixels on confirm (no OpenCV rerun).
- **BACK:** the dark-pixel 180° heuristic runs first (`apply_dark_pixel_180` for CDL_BACK only), then OCR may flip it 180° (owner 2026-12-10).
- An ML orientation classifier (PaddleX doc-orientation / Tesseract OSD) was tested in isolation and **not** added. If ever revisited: bake-off on TruckERP fixtures first, never depend on EXIF for final orientation.

---

## 5. Barcode (PDF417) and AAMVA fields

- PDF417 runs **only on the BACK**, and only on the image the applicant **confirmed** (the processed crop, after any manual rotation). The front is never a barcode source.
- **No raw-photo fallback today:** the helper supports "processed first, then original", but the only caller passes the confirmed image as both, so the original is never tried. If decoding fails → manual entry. **Owner 2026-11-16: leave as is.**
- One generic AAMVA parser for all of Canada (not 13 province parsers). Read the header (IIN, version, subfiles) — the **six-digit IIN** identifies the issuer; never infer the province from a `Z` prefix (`ZN` is shared by NB, NL, NS, NT, NU).
- Standard fields hydrated: `DAQ` licence #, `DCS`/`DAC`/`DAD` names, `DBA`/`DBD`/`DBB` dates, `DBC` sex (`1→M`, `2→F`, `9→X`), `DAU` height, `DAG`/`DAI`/`DAJ`/`DAK` address, `DCG` country. `DCA`/`DCB`/`DCD` (class / restrictions / endorsements) captured raw — meaning is province-specific.
- Since 2026-12-07 fields are read **structured**: header, subfile offsets, one element per line (section 10). Splitting at `DAY`/`Zxx` codes inside a line is only the controlled fallback for barcodes without line breaks; unknown `Zxx` values are never hydrated.
- **Issuing jurisdiction = IIN** (`license_region`, `license_issuing_country`). `DAJ` is the **residential** address jurisdiction (`address_region`) and never fills the licence jurisdiction.
- Only Ontario is proven with real fixtures. Add a province to the verified list only after a real card passes (record fixture id, size, SHA-256, IIN, AAMVA version, expected result).
- Source trust: successful PDF417 > (future) front OCR/AI > manual entry. A later source never overwrites a trusted PDF417 field.

---

## 5A. Confirmation, extracted fields and validation

- **Confirm per side** (`POST …/applicant/application/dl-confirm`, "Use This Photo"): only a side with status `PROCESSED` can be confirmed, and only while the application is `DRAFT`. A failed side cannot be confirmed — retry or capture again.
- Decoded values are written into the application's intake JSON with `field_sources = pdf417`. Status: `SUCCESS`, `NO_FIELDS_FOUND` or `FAILED`. The decode reruns only if the side was not yet confirmed, the rotation changed, or the last status was empty / failed / no fields.
- The applicant can edit any field; edits are tracked in `user_edited_fields`. Replacing the back photo removes the old PDF417 values **except** fields the applicant edited; the new decode then writes all decoded values, so it can replace an edited field. **Owner 2026-11-16: leave as is.**
- Licence data becomes a `person_credentials` row only at approval (People MASTER §3).

## 5B. Image retention

- Kept: the uploaded (browser-normalized) source image and, on success, the separate 1000×631 processed image — per side, in tenant storage area `applicant_dl`.
- On confirm, older staging images for that side are deleted (never the confirmed image, the other side's images, or anything already bound to the application).
- At approval, application files are copied to People storage (`people_documents`); the application keeps its frozen snapshot.
- No licence image or screenshot is ever committed to git (`tests/fixtures/dl/README.md`).

---

## 6. Phone capture link

Built: `https://{tenant}.truckerp.me/dl-capture/{opaque-token}` (token purpose `dl_capture`, emailed via `send_dl_capture_link_email`). No personal data in the URL; token bound to the tenant host, valid 24 h (`DL_CAPTURE_TOKEN_TTL`), revocable; one token covers front and back; progress is server-side and resumes at the first incomplete side; same server pipeline as normal upload.

---

## 7. Not built

- Guided camera with an on-screen card frame and auto-capture.
- Front OCR / AI fallback when the back barcode fails.
- SMS / QR / WhatsApp delivery of the capture link (email only today).

---

## 8. Known code issues (tracked in [repository TODO](../../TODO.md), report-first)

- **Canadian dates:** `dl_pdf417._parse_date` still tries `YYYYMMDD`, then `MMDDYYYY`, then `DDMMYYYY`. Rule: Canadian issuer → `YYYYMMDD` only; US → US order; never `DDMMYYYY`; invalid → empty for manual entry.
- **Legacy endpoints:** `POST /api/v1/onboarding/driver-license/ocr` is a placeholder returning nothing, and `POST /api/v1/onboarding/driver-license/confirm` works on the legacy `drivers` row (the `driver_profiles` mirror it described is gone: table dropped 2026-11-18). Neither is called by the web app.

## 9. Portrait and cropped-card processing: ACCEPTED 2026-12-07 (commit c197804d, owner acceptance after Demo check)

Canonical behaviour of `app/services/applicant_dl_opencv.py`, `applicant_dl_orientation.py`, `applicant_dl_preprocess.py` (evidence package: [historical accepted orientation handoff](https://github.com/mkaamirerp/trucking-erp/tree/cec69ea29bc6fe504d2c921e905052a65dcc3f2d/docs/dl_parser/sandbox_2026-12-07); [consolidated experiment and instructions](README.md)):
- **Geometry order:** normal HSV then Canny (unchanged) → card-ratio refinement of a confirmed box more than 3.5% off 1.586 (`DL_RATIO_REFINE=0` disables) → if nothing confirmed: **full-frame fallback** for an image that is already the card (ratio within 3% of 1.586, not blank; `DL_FULL_FRAME_FALLBACK=0`) → **10 px narrow edge search** (HSV then Canny; `DL_NARROW_SEARCH=0`). Normal search distance and every acceptance threshold are unchanged.
- **Orientation (both sides since 2026-12-10; on a back OCR may only flip 180°):** local Tesseract, orientation only: 800 px grayscale copy, four clockwise rotations, PSM 11, words with confidence ≥ 60 and ≥ 3 letters, tie-break by confidence sum; rotate only with ≥ 3 words and a lead of ≥ 2; otherwise unchanged ("uncertain"/"unavailable") and manual Rotate remains (`DL_OCR_ORIENTATION=0`). Words are counted and discarded: nothing is stored, logged or compared. When OCR cannot decide, the back keeps the dark-pixel 180 result. No per-jurisdiction rule.
- **Final size:** landscape 1000 × 631, portrait 631 × 1000. `final_processed_dimensions` and `final_orientation` are recorded after OCR and after every manual rotate. Debug fields: `orientation_ocr_status`, `orientation_ocr_rotate_cw_deg`, `narrow_search_used`, `full_frame_fallback`, `ratio_refine_applied`.
- **Display:** every licence image uses `DlPreviewImage` + `styles/dl-preview.css` (natural proportions, `object-fit: contain`, never stretched or cropped); Rotate (90/180/270) redraws the pixels so the box follows the new shape. Used by onboarding upload, phone capture, People licence panel (current, history, replacement) and admin thumbnails.
- **Known limit:** a photo whose card edge sits in shadow (e.g. a card on dark wood) can pass the narrow search with a slightly skewed crop. No private licence images in Git.

---

## 10. Structured AAMVA parsing: BUILT 2026-12-07, awaiting owner acceptance

Owner instruction `docs/owner_instructions/2026-12-07-aamva-structured-parser-approved.md`. Ideas and IIN data from aamva_barcode_library (MIT, Benjamin P.C. Hovinga; notice kept in `app/services/aamva_iin.py` and in `dl_pdf417.py`).

- **One parser** (`dl_pdf417.parse_aamva_text` → `aamva_intake_from_pdf417_text` → `apply_pdf417_to_intake`) for Onboarding and People. No second parser.
- **Structured first:** decoder tokens `<LF>` `<RS>` `<CR>` `<GS>` turned back into control characters, header `@ LF RS CR ANSI <IIN 6><version 2>[<jurisdiction version 2>]<entries 2>`, then 10-character designators, then each DL/ID subfile cut by offset and length and read one element per line (whole value, so `HOLIDAY` and `SUNDAY CREEK ROAD` stay whole). A subfile up to 8 characters away from its stated offset is realigned (note `subfile_offset_adjusted`).
- **Controlled fallback** when the header is not valid: line mode (name and address lines kept whole; other lines may be split at codes, and if that yields a name or address the warning `compact_barcode_unchecked` is added); compact mode only for text without line breaks, always with that warning. Never silent.
- **IIN table** `app/services/aamva_iin.py`: 72 rows, numbers and names checked against the AAMVA IIN page on 2026-12-07; owner corrections Colorado `CO` (AAMVA page says GM) and Newfoundland `NL` (library said NF). Unknown IIN → licence jurisdiction left empty, warning `issuer_unknown`; no IIN at all → `issuer_missing`.
- **Dates, one format only:** AAMVA version ≥ 3: US `MMDDCCYY`, Canada `CCYYMMDD`. Country = IIN country; if the IIN is unknown, the card's `DCG`. IIN and `DCG` disagree → dates empty, `country_conflict`. Version < 3, no header, or Mexico → dates empty, `date_format_unverified` (the library's "imperial before version 3" rule was not adopted: not verified). Invalid date → empty, `date_invalid`.
- **Name truncation** (`DDE`/`DDF`/`DDG` = `T`) → `name_truncated` warning only. No blocking, no confirmation, no identity matching.
- Warnings are stored in the intake as `license_extract_warnings` (cleared with the other PDF417 values when a new back photo is uploaded). Debug gets `aamva_parse_method`, `aamva_iin`, `aamva_version`, `aamva_parse_notes`, `aamva_warning_codes` (no personal data). **The screens do not show the warnings yet** (not in scope).
- Not changed: OpenCV, OCR orientation, ZXing scanning, database schema. Deferred (owner): version 1 fields (`DAR`/`DAS`/`DAT`), name suffix `DCU`, REAL ID `DDA`.
- Verified on the Demo container 2026-12-07 (new files loaded from a temporary folder, running app not changed): NY sample back (IIN 636001, version 7) and both stored Ontario backs (apps 287 and 417; IIN 636012, version 9) read structured, no warnings, Ontario dates in the right order.
- **Follow-up 2026-12-07** (`docs/owner_instructions/2026-12-07-parser-warnings-cleanup-deploy.md`):
  - Subfile **ends at its segment terminator (CR)**. The stated length is only a cross-check, so a wrong length neither cuts the last element nor runs into the next subfile (note `subfile_length_adjusted`).
  - AAMVA Annex D (checked in the 2020 standard): `DCG` = "Country in which DL/ID is issued"; `DAJ` = "State portion of the cardholder address". So **dates follow the issuing country only**, and a different residence never blocks them. `address_country` and `zip_code` now come from `DAJ` (US/CA codes from the IIN table; otherwise empty), no longer from `DCG`. A conflict between the IIN and `DCG` (both describe the issuer) still leaves dates empty.
  - **Screens:** an informational box, "Notes from the licence barcode (for information)", on the Onboarding licence step (above License Details) and on the People licence panel (replace step 2 and temporary licence). Shared component `DlParserWarnings.tsx`; People endpoints return `warnings`. No checkbox, blocking or approval step.
  - **Deployed to Demo 2026-12-07** (rollback images `rollback/truckerp-api:pre-aamva-1207-1855`, `rollback/truckerp-nginx:pre-aamva-1207-1855`). Awaiting owner visual acceptance.
  - ~~Known limit: the Onboarding "Country" selector drives both lists.~~ Fixed 2026-12-07 (`docs/owner_instructions/2026-12-07-separate-residential-and-issuing-country.md`). Onboarding licence step: a "Licence Issuing Country" selector (existing intake key `license_issuing_country`, filled from the PDF417 IIN) controls only the licence province/state list, the class labels and the Canadian-only Conditions field. With no country it lists both countries; choosing a province sets the country. The address block has its own "Address Country" (`address_country`, from `DAJ`) controlling only the address fields. People Replace licence and the temporary licence screen now fill the issuing country from the barcode (`READ_KEYS` gained `license_issuing_country`). Admin application review shows and edits **Issuing Country** (stored `intake_payload.license_issuing_country`; the review patch accepts `license_issuing_country`). No database change. Deployed to Demo 2026-12-07 (owner instruction `2026-12-07-admin-review-issuing-country-deploy.md`).


## 11. Mixed-method geometry sandbox — 2026-12-07, experimental only (integrated as primary engine 2026-12-08, see section 3 note)

The owner requested consolidation under [docs/dl](README.md) (complete technical report, four exact Python scripts, V3 measurements and [Claude integration instructions](INTEGRATION.md)). 20/20 met the sandbox >=93% boundary-IoU criterion (mean 97.46%, min 94.74%); not a production acceptance pass. The experiment used grayscale/LAB/HSV saturation, Otsu/adaptive/Canny proposals, inside/outside contrast ranking and angular edge refinement, without fixed gamma or brightness. No current runtime change. Section 9 remains authoritative for accepted orientation, final dimensions and shared preview behavior; preserve 1544 scale and original-pixel warp. Full-frame priority and lab gates are experimental and require negative testing. Independent holdout, barcode, OCR orientation, UI and latency verification remain open. Earlier standalone sandbox handoff is superseded in the current tree, with history retained; AAMVA and other established behavior unchanged.

## Scanner engine: DL and Document profiles (owner 2026-12-10; built, not connected to any upload)

`app/services/scanner/`: `scan(data, profile, corners=None, crop=True)`. The upload field decides the profile (`profile_for_purpose`: licence uploads are `dl`, everything else `document`). `dl` runs the pipeline above unchanged; enhancement is off until the owner picks one. `document` finds the page (`paper_detect.py`, reuses `applicant_dl_mixed` helpers, no card ratio), crops only when confident, otherwise returns suggested corners for the user; then the approved V4 (`reference_profiles.py`, unchanged). The original bytes are never modified. Results: [test report](SCANNER_TEST_REPORT.md).

## Demo performance trial — 2026-12-11

The [owner instruction index](../owner_instructions/INDEX.md) records Demo deployment of scanner optimization `25383526` and timer `f5c900c3`, with rollback baseline `061fa2e5`. Upload workflow acceptance remains with the owner. Owner-authorized temporary Demo trial only; see [verbatim approval and rollback record](OWNER_INSTRUCTIONS.md#2026-12-11-deploy-optimized-scanner-demo). This does not establish production deployment or final acceptance. Historical V3 reports describe their own dated checkpoints. The separate universal document profile status above must not be inferred from the licence optimization trial.
