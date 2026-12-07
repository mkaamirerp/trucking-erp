# Five owner-approved sandbox outputs

Reported from ChatGPT sandbox, 2026-12-07. Visual approvals refer to the actual processed images shown in chat, not integrated production behavior. Timing is approximate and environment-specific. Images retained privately in chat/sandbox; do not commit them.

| Sample | Geometry path | Final shape | OCR counts (0/90/180/270 clockwise) | Winner |
|---|---|---|---|---|
| SK cropped specimen | normal fails; full-frame succeeds | 1000x631 | 28/0/7/0 | 0 |
| ON red background | normal HSV; identical with fallback on/off | 1000x631 | 8/1/1/1 | 0 |
| NY white background | normal and full-frame fail; 10px trial succeeds | 631x1000 | 2/3/1/17 | 270 |
| NY angled on wood | normal four corners | 631x1000 | 0/4/1/21 | 270 |
| NY upside down angled | normal four corners | 631x1000 | 0/21/1/3 | 90 |

SK source 1800x1129, ratio 1.5943, deviation ~0.54%. NY first narrow trial edge inliers 148/118/155/121. The first NY crop was manually oriented for initial visual acceptance, then four-rotation OCR separately succeeded; the latter two NY tests applied OCR automatically. OCR trials used grayscale long side 800, Tesseract 5.5.0, PSM 11, confidence >=60, >=3 alphabetic letters. Reported OCR trial sums SK 1.51s, ON 1.56s, NY 1.27s; not a deployment benchmark. Earlier fallback negative test accepted ordinary bordered document: geometry is not document identity. Minor corner background on angled NY was visually accepted.

The actual downloaded replacement from chat compiled and passed the first NY geometry case. Reference OCR confidence gates and serial execution are proposed integration details; the later NY experiments used concurrent four-rotation scoring. No five-image consolidated run, OSD comparison, Pennsylvania sample, barcode orientation change or browser acceptance completed here. Current main subsequently added ratio refinement; rerun against current main plus integrated changes.

Reproduction: load private originals with EXIF correction; prepare JPEG detection copy at long side <=1544; call current OpenCV engine with front dark-pixel flip disabled; map detected corners to original pixels; warp; run orientation helper on final crop; encode using existing JPEG settings; show actual output and compare against approved images in conversation. Run normal path before narrow retry. Report geometry method, rotation, shape, status and time only, not recognized text.
