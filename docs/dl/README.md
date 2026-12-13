# DL mixed-method card detector — historical sandbox report and handoff

> Historical evidence: deployment and acceptance statements below describe the dated experiment, not current Demo status. Current authority: [MASTER](MASTER.md); later decisions: [OWNER_INSTRUCTIONS](OWNER_INSTRUCTIONS.md).

**Status:** sections 1-6 are the sandbox report (experimental evidence). Section 7 is the production integration (V3 primary engine, built 2026-12-08, not deployed, awaiting owner review). 2026-12-07 (owner local time; repository UTC rolls into 12-08). Owner authorized sandbox experiments and this documentation consolidation, not a production code change or deployment. Canonical currently accepted behavior remains in [DL MASTER](MASTER.md), particularly section 9. This directory supersedes the old sandbox handoff; the previous accepted portrait/orientation implementation is retained, not reverted. Read [implementation instructions](INTEGRATION.md) first when implementing. Prior package is preserved in [Git history at cec69ea2](https://github.com/mkaamirerp/trucking-erp/tree/cec69ea29bc6fe504d2c921e905052a65dcc3f2d/docs/dl_parser/sandbox_2026-12-07).

## 1. Side-by-side technical comparison

| Component | Existing Demo engine (accepted baseline at 7355f796) | V3 successful sandbox experiment |
|---|---|---|
| Detection image resize | Maximum long side 1544 | Unchanged, max 1544 |
| Brightness adjustment | None | None |
| Gamma correction | None | None in final algorithm |
| Colour space | HSV | Grayscale, LAB A/B and HSV saturation |
| Black and white | Not primary finder | Otsu and adaptive thresholding |
| Gaussian blur | Existing preprocessing | Multiple kernel sizes |
| Morphology | Existing colour masks | Opening/closing across multiple masks |
| Canny | Backup locator | Independent candidate finder |
| Contours | Existing rough locator | Contours, convex hulls, polygon approximations and min-area boxes |
| Rectangle selection | HSV priority then Canny fallback | Generate multiple candidates and rank together |
| Boundary validation | Gradient and geometric confirmation | Narrow and wide inside/outside LAB surface differences |
| Edge adjustment | Existing edge search and ratio refinement | Independent position and angle adjustment of each edge |
| Aspect ratio | Geometry validation and refinement | Supporting geometric evidence, with experimental full-frame exception |
| Perspective correction | Original pixels | Original pixels |
| New libraries | None | None (existing OpenCV, NumPy, Pillow; standard library) |

Neither brightness reduction nor gamma correction is used in the final V3 algorithm. This is not a claim that the current production engine was changed.

## 2. Complete sequence

1. Preserve the original source photograph (EXIF-aware).
2. Temporary detection copy: long side <=1544, aspect preserved, INTER_AREA, never upscale; JPEG encode/decode as in the sandbox. Browser source ceiling remains 2400. Detection coordinates mapped back using independent source/work X and Y scales.
3. Create grayscale, LAB A, LAB B, HSV saturation channels. Generate Otsu binary masks (both polarities), adaptive grayscale masks (both polarities), and Canny edge masks.
4. Morphological opening/closing to connect physical boundaries and remove noise.
5. findContours, convex hull, approxPolyDP, minAreaRect proposals. Geometry gate and duplicate removal.
6. Score actual inside/outside surface differences along all four edges using narrow/wide strips. Refine offsets initially, then independent endpoint offsets and line intersections.
7. Rank candidates, retain prior candidates and compare refined ones. V3 experimental full-frame priority is explicitly NOT a production acceptance rule.
8. Map selected corners to untouched original source pixels and perspective warp. Final reading orientation is a separate accepted production stage: landscape 1000 x 631, portrait 631 x 1000; do not infer reading orientation from source-photo orientation or from the long side of a rectangle. See INTEGRATION.md.

## 3. Actual parameters from the scripts

| Operation | Values |
|---|---|
| Otsu Gaussian blur | 5, 15, 31 |
| Canny Gaussian blur | 5, 11, 21 |
| Canny thresholds | 10/30, 25/75, 50/150 |
| Otsu morphological closing | 9 x 9, 25 x 25 elliptical |
| Otsu morphological opening | 5 x 5 elliptical |
| Canny closing | 9 x 9 |
| Adaptive threshold block size | 31, 81, 151 |
| Adaptive threshold constant | 5 |
| Adaptive morphological closing | 21 x 21 |
| Polygon approximation | 1.2%, 2%, 3.5%, 5% perimeter |
| Binary polarity | Normal and inverted |
| Contours per mask | Top 8; stop below 2.5% contour area |
| Min-area rectangle proposal | Contour area >8% |
| Experimental geometry filter | Convex; 3.5% < polygon area <=100.1%; ratio 1.12–2.35; min side >75 px; max absolute adjacent angle cosine <=0.65 |
| Duplicate suppression | IoU >0.985 |
| Initial parallel refinement | +/-24 px, step 2 |
| Wide inside/outside sample offsets | -44,-30,-20,-12,-6,-3,+3,+6,+12,+20,+30,+44 px |
| Sampling | 100 positions from 6% to 94% of each edge; angular refinement uses 80 positions from 8% to 92% |
| Final rank | (wide + 0.4*near + 0.15*old) * sqrt(area) |

These are experimental settings, not authorization to relax accepted production geometry gates. The minimum area, permissive ratio/angle bounds, large refinements and area-weighting may cause false accepts. Preserve code as evidence, evaluate before adopting.

## 4. Iterations and actual results

V1: mixed candidates plus surface scoring; 16/20 geometry matches reported during exploratory work. The standalone V1 ranking/export harness was not retained as a separate script; run.py is the initial proposal/scoring harness and rank.py computes candidate features, not the exact later V1 contact-sheet export. Do not claim the four files reproduce every intermediate visual without that distinction.

V2: independent endpoint adjustment lets the edge rotate as well as translate. 18/20 geometry matches. Ontario IMG_6447 98.11%, Florida paper inverted close 96.96%, inverted distant 96.36%; Florida angled brick 90.82% and tight Ontario scan 76.89% remained below 93%.

V3: retained earlier candidates and increased edge search range; 20/20 geometry matches. Full-frame priority recovered tightly cropped images.

| Parameter | V2 | V3 |
|---|---:|---:|
| Boundary offset samples | +/-75 px | +/-175 px |
| Endpoint adjustments | +/-60 px | +/-160 px |
| Endpoint increment | 4 px | 8 px |
| Candidates refined per pass | Top 20 | Top 20 |
| Full-frame selection | Normal ranking | Priority when abs(frame ratio - 1.586) < 0.03 and full-frame candidate exists |

The initial proposal generator makes a full-frame candidate when abs(frame ratio - 1.586) < 0.05. This is an absolute ratio difference, not a percentage. In contrast the existing production full-frame fallback uses relative 3% error and other gates; do not confuse the two.

### V3 actual measurements

20/20 >=93% intersection-over-union (IoU) against manually marked reference polygons; mean 97.46%, min 94.74%. Five known-good Ontario controls retained. These figures were independently recalculated from the saved results file at handoff.

| Fixture index | Photograph | Boundary IoU | Selected method |
|---:|---|---:|---|
| 0 | Ontario IMG_9084 | 97.62% | otsu3/15/25/True refined angular |
| 1 | Ontario IMG_9086 | 98.09% | full-frame |
| 2 | Ontario IMG_6444 | 98.61% | otsu2/5/9/False box refined angular angular |
| 3 | Ontario IMG_6446 | 97.11% | otsu3/5/9/True box angular |
| 4 | Ontario IMG_6447 | 98.11% | edge0/11/25 refined angular |
| 5 | Ontario IMG_8820 | 96.90% | otsu0/5/9/False angular |
| 6 | Florida white wall | 99.40% | otsu0/31/25/True box refined angular |
| 7 | Florida brick close | 97.71% | otsu3/5/9/True refined angular |
| 8 | Florida brick angled | 98.57% | edge0/11/25 box refined angular |
| 9 | Florida brick distant | 96.93% | edge0/21/10 refined angular |
| 10 | Florida paper upright close | 97.07% | otsu2/15/25/False refined angular |
| 11 | Florida paper upright distant | 97.09% | otsu2/15/25/True box angular |
| 12 | Florida paper inverted close | 96.45% | otsu2/31/9/False refined angular |
| 13 | Florida paper inverted distant | 96.09% | otsu2/5/25/False refined angular |
| 14 | Texas portrait | 98.11% | edge3/5/10 angular |
| 15 | New York white background | 97.47% | otsu3/5/25/False box angular angular |
| 16 | New York wood | 96.06% | otsu2/5/25/True refined angular |
| 17 | New York wood inverted | 97.13% | otsu1/5/9/False refined angular |
| 18 | California | 94.74% | otsu2/15/25/True box refined angular |
| 19 | Saskatchewan | 100.00% | full-frame |

[Raw measurements](results.json) contain geometry and numerical features only. Reference outlines were hand-estimated from contact sheets and transformed to the detection image; not pixel-perfect ground truth. The rank function does not use reference corners or IoU, but parameters were iterated on this same set. These are in-sample geometry results, not independent generalization or proof that every crop contains all required pixels. California is still imperfect. OCR reading orientation and PDF417 decoding were not run in the V3 battery. Timings and production throughput are not established.

### Earlier preprocessing comparison (nine Florida/Texas photographs)

| Method | Correct geometry (of 9) |
|---|---:|
| Existing engine | 2 |
| Gamma 0.5 | 1 |
| Gamma 0.75 | 1 |
| Gamma 1.5 | 2 |
| Gamma 2.0 | 2 |
| Gamma 2.5 | 2 |
| CLAHE | 2 |

These are previously reported exploratory results on a different sample population and acceptance criterion; not an apples-to-apples benchmark with the expanded 20 images. In the controlled 12-background experiment, original 6/12, gamma 0.75 and 2.0 each 11/12, neither universal. On the exact Demo JPEG for IMG_8820, see [Dev Lab](lab/index.html): baseline strict_cool 1.5790 and 9.97% (wrong panel), brightness 80% 1.5493 and 46.98% (background), 60% 1.5844 and 10% (wrong), 40% 1.5679 and 9.91% (wrong), gamma 2.0 legacy_cool 1.6083 and 24.99% (whole card). This proves near-perfect ratio can accompany a false crop. GrabCut was also investigated, with mixed successes and failures, not used in V3.

### Research leads

Background reading: [Otsu and morphological contour detection](https://stackoverflow.com/questions/25142987/detect-non-closed-contour-on-opencv/25145305), [quadrilateral detection](https://stackoverflow.com/questions/44127342/detect-card-minarea-quadrilateral-from-contour-opencv/44131530), [Approach for Document Detection by Contours and Contrasts](https://ieeexplore.ieee.org/abstract/document/9413271), [OpenScan](https://github.com/alexeygrigorev/openscan), [Andrew Campbell document scanner](https://github.com/andrewdcampbell/OpenCV-Document-Scanner), MIDV-2020 annotated identity-document dataset. These were ideas to investigate, not imported third-party runtime code.

## 5. Actual code and reproduction

| File | Responsibility |
|---|---|
| [run.py](code/run.py) | Image resize, channels, mask proposals, contours, geometry, scoring, first parallel refinement and initial harness |
| [rank.py](code/rank.py) | Inside/outside LAB strip features; generate candidate cache |
| [refine2.py](code/refine2.py) | V2 endpoint/angle refinement |
| [refine3.py](code/refine3.py) | V3 expanded search, candidate preservation, full-frame priority |
| [results.json](results.json) | Exact saved V3 selected candidates and oracle IoU |

The four source files are the original sandbox artifacts, not reconstructed pseudo-code. They are frozen evidence, not drop-in production modules. They expect /mnt/data/mixed_lab/files.json at import and private source images at paths in its ordered list. For a reproducibility run, copy scripts to a PRIVATE directory outside the worktree, supply a local files.json mapping indexes 0–19 as above (never commit original filenames containing licence numbers or images), and set D in that private copy to the private lab directory if necessary. Run rank.py, then refine2.py, then refine3.py; run.py is the separate initial experiment. Reference coordinates are calibrated to the original image/contact sheet order and dimensions; changing fixture files invalidates that benchmark. No manual reference points enter candidate ranking. Do not integrate the fixture manifest, hardcoded references, oracle metrics, cached candidates, or lab file I/O into runtime. No private images or screenshots in Git; actual comparison sheets remain in private conversation/sandbox or authorized Demo storage. The report preserves the numbers and exact source.

## 6. Conclusion

The breakthrough was combining candidate-generation methods with inside/outside boundary scoring and independent angular refinement, not brightness or gamma. The 1544 detection foundation remains locked. Preserve all currently working production paths and portrait/landscape behavior. The next gate is independent reproduction, negative testing, visual approval, orientation and barcode regression, and measured latency, not immediate replacement or deployment.

## 7. Production integration: V3 as the primary engine (BUILT 2026-12-08, NOT deployed, awaiting owner review)

Owner instruction [2026-12-08-v3-complete-engine-replacement](OWNER_INSTRUCTIONS.md#2026-12-08-v3-complete-engine-replacement) replaced the restricted inner-panel use (commit 01bf51ad). Code: `app/services/applicant_dl_mixed.py` (V3), `app/services/applicant_dl_opencv.py` (`process_driver_license_image`, `geometry_engine()`).

- **V3 runs on every photo, alone.** The old HSV/Canny engine is not run and cannot influence V3 candidates or selection. `DL_GEOMETRY_ENGINE=legacy` is the rollback switch: the old engine (HSV, Canny, ratio refine, full-frame fallback, narrow search) runs instead, exactly as before. The 80% enclosure, 1.3x growth and weak-edge trigger of the earlier integration are removed.
- **Candidate chain = frozen sandbox code** (run.py `generate` incl. its full-frame proposal, `refine`, rank.py `features`, refine2/refine3 `edgefit`, `rankval`), parameters unchanged, on the 1544 working copy. No brightness or gamma change. Corners are mapped to original pixels for the warp; front OCR orientation, back dark-pixel 180, manual Rotate, PDF417 and AAMVA are unchanged; final 1000x631 or 631x1000.
- **Selection replaced (the sandbox's weak point).** refine3's "top rankval, or the full frame whenever the photo ratio is within 0.03 of 1.586" picked face photos (Texas, Utah, Tamil Nadu samples), the white body under a header band (specimen front), printed panels, a blank licence-shaped wall and a plain orange rectangle. `select_card` walks the same ranked rows and takes the first box with card evidence:

| Evidence | Rule | What it stops |
|---|---|---|
| Card shape | ratio 1.46-1.76, corners within 20 deg, area >= 8% | face photos (1.16-1.45), header-less body (1.85), tiny boxes |
| Edges | wide >= 12; each side has a colour step (> 8) on >= 60% of its 10 segments; one unconfirmed side only on the photo border (more only for a box >= 90% of the photo); a box touching the border must be >= 50% of the photo | boxes reaching into background (IMG_9086, IMG_8820 outer boxes), a face photo resting on the photo border |
| Print | >= 1% Canny edge pixels inside | blank walls, boards, plain rectangles |
| Outer boundary | a larger card box (>= 1.2x) holding >= 90% of it, ring with print, wins (repeated) | face photo -> card, panel -> card, body -> card with header |
| Full frame | ratio within 0.03 of 1.586 AND print in all four quarters; used only when no card box exists, or for a flat scan (box >= 80% of the photo, its ratio off 1.586 by more than the frame's + 0.05, ring with print) | ratio-only acceptance (blank licence-shaped frame, wall) |

- **Battery (37 photos, full upload pipeline, same bytes, sequential on the EC2 host):** V3 right on 32, old engine right on 23; no photo worse. Mean 2.68 s old / 3.35 s V3 per photo, V3 max 5.9 s (candidates ~2.2 s, selection ~0.01 s). Every back that decoded before still decodes (specimens 22 fields, NY 24); IMG_8820 now crops the whole card and decodes (22 fields) after one manual 180 Rotate. Still wrong with both engines: Texas sample (scan cut inside the card, no card edge exists), three UI screenshots (app window = printed rectangle), IMG_8789 (expected FAIL, both crop the visible card). Per-photo table and public sheets: [docs/dl/lab](lab/index.html#2026-12-08_V3_primary_engine); private sheets stay on the server.
- **Not verified:** GPT's 20 sandbox photos (Florida, California, Saskatchewan, NY wood) are not on this server; Demo browser flow; deployment.
