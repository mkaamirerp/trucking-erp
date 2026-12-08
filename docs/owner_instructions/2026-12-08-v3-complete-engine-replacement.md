# 2026-12-08 — Owner decision: complete V3 detection engine replacement (verbatim)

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
