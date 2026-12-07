# 2026-12-07 — Driving licence identity verification: local OCR investigation (saved verbatim)

The owner approves investigating local OCR for reading the visible information on the front of a driving licence.

Do not use Claude Vision, OpenAI Vision or any other external AI service for driving licence extraction at this stage.

## 1. Existing infrastructure
Reuse: existing OpenCV preprocessing; existing PDF417 barcode reader; existing licence identity comparison service; existing real licence test fixtures.
Do not build a separate licence parser or duplicate the existing extraction infrastructure.

## 2. Local OCR evaluation
Investigate and benchmark: Tesseract OCR; PaddleOCR; other suitable lightweight local OCR libraries, if necessary.
For PDF documents, distinguish between embedded readable text and scanned images requiring OCR.
Everything must run locally on our server.

## 3. Required extraction fields
Initially concentrate on: first name; last name; date of birth; driving licence number.
Also report whether the following can be extracted reliably: issuing jurisdiction; licence class; issue date; expiry date; restrictions and conditions.
The immediate objective is reliable identity verification, not replacing the entire existing parser.

## 4. Image preprocessing
Reuse existing OpenCV infrastructure. Investigate whether accuracy improves with: rotation; perspective correction; cropping; contrast enhancement; glare reduction; noise reduction; grayscale conversion.
Compare original images against processed images. Do not assume preprocessing always improves OCR.

## 5. Test scenarios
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

## 6. Proposed verification rules
- Successfully extracted matching identity: allow.
- Clearly different identity: block.
- Different date of birth: block.
- Contradictory front and back information: block.
- Minor name variation with sufficient supporting identity evidence: manual verification.
- Identity cannot be established: block and request better images.
A written reason alone must never substitute for missing identity evidence.
Front-only uploads should be acceptable if identity can be reliably established.

## 7. Benchmark report
For each OCR engine, report: installation requirements; additional dependencies; disk space; memory; CPU requirements; processing time per licence; extraction accuracy by field; incorrect extractions; unreadable fields; licence and commercial-use requirements.
Use a side-by-side comparison of actual results. Recommend the most suitable engine based on measured performance, not advertised capabilities.
Check server disk availability before installing large OCR models. Maintain our minimum free disk requirement.

## 8. Scope
Investigation and benchmark only. No production application changes. No database migrations. No deployment. No external AI requests. No changes to original application history. No changes to authoritative People records. Do not start slice 3.
Save this instruction verbatim in the owner instructions folder and update the INDEX.
Report the results for owner review before integrating the selected OCR engine.
