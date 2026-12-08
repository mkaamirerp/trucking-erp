# Owner instruction 2026-12-08: implement the V3 mixed DL detector from the docs/dl handoff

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
