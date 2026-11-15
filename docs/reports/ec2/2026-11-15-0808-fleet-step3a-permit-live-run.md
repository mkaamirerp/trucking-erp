# Fleet step 3a follow-up: live run on the permit sample + first tuning — branch people-slice-1 (no deploy, nothing saved, sample untouched)
Commit: see `git log`. Live run inside truckerp-api (module + sample piped in, temp files in RAM only), 300 dpi as ordered.
- Run 1 (before tuning): 173 s. Rotation 90 chosen. Fields it filled were WRONG (make/model/fuel/owner taken from the notice text printed on the same page): correct = no.
- Fix: a field label now counts only with its French twin beside/under it; wider vertical tolerance for right-hand values; VIN candidates ending in letters rank lower; digit-only plates allowed (conf <= 0.55). 35 tests pass (tools/run_tests.sh).
- Run 2 (after): 159 s, rotation 90, 3 labels anchored. VIN 1XKYD49X9FJ973044: NOT FOUND (11 candidates, true VIN not among them; OCR gave a junk prefix + "XKYD49X9F1973" and lost the last 3 characters).
- Per field after tuning: colour found (value not verified by me); year, make, model, fuel, axles, plate, expiry, gross weight, owner, permit number: not found. Wrong values are gone, but most real values are still unread. I cannot judge "correct" for colour without seeing the data.
- Conclusion: at 300 dpi this scan is not reliably readable by this pipeline. Your own test at 400 dpi got the VIN almost right.
Decisions: 1) Re-run at 400 dpi (and keep 300 as fallback)? 2) Add a crop step: find the VIN label, re-OCR just that strip upscaled, instead of whole-page guessing? 3) Cut run time (now ~160 s): score rotation on a smaller copy only — OK?
