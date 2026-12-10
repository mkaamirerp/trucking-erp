# Scanner test report, 2026-12-10

Instruction: [record](../owner_instructions/2026-12-10-universal-scanner-two-profiles.md). The scanner (`app/services/scanner/`) is built and tested in a container. It is **not** connected to any upload and not in the running application. Photos and pictures are personal data and are not in git.

## Real PODs (3)

| POD | Corners | Confidence | Result |
|---|---|---|---|
| 1, bill of lading | correct by eye | low (one faint edge) | user is asked to confirm |
| 2, scale ticket | correct by eye | low (one faint edge) | user is asked to confirm |
| 3, farm ticket | correct by eye | high | cropped automatically |

V4 on all three: faint print readable; highlights, stamps and signatures kept. The confidence threshold stays as it is (owner, 2026-12-10).

## Other paper

- 2 earlier real photos (toll bill, flat fuel receipt): both low confidence. On the toll bill the detector first picked a printed box inside the page; it now suggests the whole photo.
- 10 generated scenes (not real photos): 7 cropped automatically, all within 0.4% of the true corners; 3 asked the user (page on a white desk, page cut off by the photo edge, two overlapping pages).
- No real certificate photo has been tested.

## Driving licences (20 real or sample photos)

- Checked by eye: 16 cropped correctly, 10 and 18 found no card, **08 returns almost the whole photo** and **14 is clipped on the left**. The program reports 08 and 14 as successful. (An earlier version of this report said 18 cropped.)
- 08: the correct box is picked first, then the V3 "outer boundary" rule replaces it with a box covering 82% of the photo. With that rule switched off for a test, 08 crops correctly. Nothing changed. 14 not investigated.
- On all 20 the `dl` profile output is identical to the existing pipeline. The existing DL code is unchanged.
- The photos came out of a comparison page and may have been resized or recompressed.
- Enhancement is off by default until the owner picks: A none, B `dl_ontario_lighting`, C `dl_usa_detail`.

### Why 10 and 18 fail (investigation only; nothing changed)

Outlines below were marked by hand and run through the existing rules.

- **10:** the card is small and brick lines compete with its edges. The correct outline passes every rule (ratio 1.72, area 15%), but it is not among the 91 candidates the detector proposes (75 rejected on ratio, 10 weak edges). The gap is in candidate finding.
- **18:** steep camera angle. The card appears 1.31 : 1 and the rule needs 1.46 to 1.76, so the correct outline is rejected on ratio. With perspective removed it is about 1.65 : 1. The gap is that the ratio rule measures the tilted shape.

## Automated tests

`tests/test_scanner.py` and `tests/test_dev_review.py` pass. `tests/test_authz_route_gate.py` passes. One test in `tests/test_authz_route_coverage_guard.py` fails on three payroll view routes; it failed before this work.

An earlier run of the older `tests/test_*dl*.py` files had 5 failures (3 in `test_applicant_dl_purge.py`, 2 in `test_dl_capture.py`) and left rows on Demo (see TODO.md). Those failures were not investigated.

## Review page (temporary)

`https://demo.truckerp.me/api/v1/dev-review/`, signed-in Demo tenant admin only (`app/routers/dev_review.py`). Pictures are in `<LOCAL_STORAGE_DIR>/_review`. Signed-out requests get 401. Remove the router and the folder after the review.
