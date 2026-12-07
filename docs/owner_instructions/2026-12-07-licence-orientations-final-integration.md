# 2026-12-07 — Driving licence: both orientations everywhere + final processing integration (saved verbatim)

## Instruction 1

Landscape
1000 × 631 pixelsOntario, Saskatchewan

Portrait
631 × 1000 pixelsNew York vertical permit


Both must be supported everywhere we display a driving licence, including onboarding, People, compliance, licence replacement and document history. No stretching, clipping or forcing a portrait licence into a landscape box.

## Instruction 2

# Driving Licence Processing — Final Integration

## 1. Preserve the existing engine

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

## 2. Narrow edge-search fallback

Our first New York vertical licence failed the normal four-corner detection but succeeded when the edge-search distance was reduced to 10 pixels.

Implement a secondary 10-pixel edge-search attempt only when the normal detection path fails.

Do not change the normal search distance or existing geometry acceptance thresholds.

## 3. OCR for orientation only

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

## 4. Back of driving licence

Preserve the existing PDF417 barcode parser.

Do not introduce unnecessary OCR on the back. Barcode-based orientation may be considered separately if the existing decoder provides reliable orientation metadata.

## 5. Final image dimensions

After orientation correction:

- Landscape: 1000 × 631 pixels.
- Portrait: 631 × 1000 pixels.

Do not force the final image into landscape.

Update final image metadata after rotation.

## 6. Frontend

All driving licence preview components must support both orientations dynamically.

Remove fixed landscape aspect-ratio constraints.

Use natural image proportions, responsive sizing and `object-fit: contain`.

Never stretch or crop the processed licence for display.

Front and back previews may have different orientations.

The existing Rotate button must support 90°, 180° and 270° rotations, with the preview container automatically adapting to the resulting dimensions.

Apply this consistently to onboarding, People, licence replacement, compliance and document history.

## 7. Approved sandbox samples

Five images were processed and visually approved by the owner:

- Saskatchewan — pre-cropped specimen.
- Ontario — landscape licence on red background.
- New York — portrait licence on white background.
- New York — portrait licence photographed at an angle on wood.
- New York — upside-down portrait licence with perspective distortion.

Preserve these visual results.

## 8. Scope and acceptance

Integrate only these approved improvements. Run the five samples through the consolidated implementation and verify the actual frontend previews.

Do not run the full regression suite, redesign other modules or add unnecessary dependencies.

Stop for owner visual acceptance before further changes.
