# 2026-12-10 — Scanner speed: keep V3, eliminate unnecessary work (follows 2026-12-10-scanner-performance-optimization)

Verbatim:

> The scanner is now taking approximately 7 seconds in actual Demo usage, compared with 1.9 seconds before V3.
>
> Our V3 improvements are primarily mathematical calculations and OpenCV operations. Your profiling confirms that mathematical refinement added only 57 ms. Therefore, do not remove or compromise our mathematical improvements to gain speed.
>
> Investigate the implementation itself:
>
> 1. Why are we generating 90 detection variations for every photograph?
> 2. How many variations produce duplicate or nearly identical candidates?
> 3. Are we repeatedly scoring and refining the same boundaries?
> 4. Are we repeating preprocessing operations that could be calculated once and reused?
> 5. Are there unnecessary Python loops that could be vectorized with NumPy?
> 6. Are we performing operations on full-resolution images when smaller images would provide equivalent results?
> 7. Why are we performing four complete OCR passes just to determine orientation? Investigate lightweight orientation detection. At minimum, when geometry reliably establishes landscape orientation, eliminate the unnecessary 90° and 270° OCR passes.
> 8. Can we reuse the orientation OCR results for licence parsing instead of running OCR again?
> 9. Can we execute detection methods progressively, retaining all 90 methods as fallbacks for difficult photographs?
> 10. Can we deduplicate candidates before expensive scoring and refinement?
>
> Do not simply parallelize unnecessary work. First eliminate unnecessary work, then investigate parallel processing.
>
> Our target is under two seconds for normal photographs, with additional processing reserved for difficult photographs.
>
> Preserve V3's mathematical foundation and image quality. Benchmark every optimization independently against the same 20 original photographs. Report actual timings, accuracy and any regressions.
>
> Do not deploy until approved.

 we have to find a solution with in we are not going back to the old one
