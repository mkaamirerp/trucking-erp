# Fleet step 3b: permit VIN-only quick read + NHTSA confirm — branch people-slice-1 (no UI/endpoint/storage; no migration/config; not deployed)
Commit: see `git log`. New `app/services/fleet_permit_vin.py` (+ `find_vin_quick` in the reader); reuses my Fleet `fleet_vin_lookup`.
- OCR now only finds the VIN: page 1, 4 rotations in parallel, tesseract limited to VIN characters (no I/O/Q), no deskew/sharpen, second larger pass only if the first finds nothing.
- Every check-digit-valid candidate is returned ranked; top 6 go to NHTSA together (only the VIN is sent); a candidate NHTSA decodes cleanly = `confirmed`. 1 read for J (same check digit) is offered as a J variant in the letter zone.
- Tests (tools/run_tests.sh): reader+vin+vin-lookup files all pass (46 + 27 new/old); fabricated data, OCR and HTTP mocked.
- LIVE on the sample (truckerp-api, RAM temp only, 300 dpi): VIN 1XKYD49X9FJ973044 found (rank 2 of 27) and confirmed by NHTSA: 2015 Kenworth T680, Cummins ISX, 400 hp, diesel. Run time 25 s (was ~160 s). Correct: yes (VIN matches your true VIN).
- Tried a smaller first pass (faster, 19 s): it misread the VIN and NHTSA decoded a wrong string as another make, so it was reverted. Lesson: always show NHTSA's decode to a person; never auto-accept an unconfirmed VIN.
- Not done: other permit fields (plate, expiry, etc.) are still unreliable per the earlier report; no endpoint/UI yet.
Decisions: 1) Is 25 s acceptable for a background upload step, or cut further (e.g. rotation hint)? 2) Next: upload box on Add Truck that calls this and fills the VIN + NHTSA fields, with the person confirming?
