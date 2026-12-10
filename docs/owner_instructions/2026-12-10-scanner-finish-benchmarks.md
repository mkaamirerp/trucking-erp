# 2026-12-10 — Scanner speed: finish the benchmarks, report, change nothing more

Verbatim:

> Excellent findings. This confirms that the problem is largely redundant processing rather than V3's mathematical complexity.
>
> 1. Refining the same boundary 40 times is unnecessary. Deduplicate candidates before refinement, while preserving genuinely different boundaries.
> 2. If five of the 90 detection methods cover all successful direct detections, prioritize those five. Retain the remaining 85 as progressive fallbacks.
> 3. For OCR orientation, use early acceptance when confidence is sufficiently high. Ensure word count alone does not incorrectly accept an upside-down or sideways licence.
> 4. Eliminate duplicate decoding and perspective correction.
> 5. Preserve all V3 mathematical improvements and existing detection capabilities.
> 6. Measure the combined improvements after benchmarking each optimization independently.
> 7. Report minimum, median, maximum and per-photo processing times, not just averages.
> 8. Compare the final crops and orientation against the baseline for all 20 photographs.
> 9. Measure actual end-to-end preview time as well as server processing time.
>
> Eliminating redundant refinement and OCR alone could potentially save approximately 2.3 seconds, even before progressive detection improvements.
>
> Our objective remains under two seconds for normal photographs, with additional processing permitted for difficult ones.
>
> Finish the current benchmarks. Do not introduce additional changes or deploy to Demo until we review the results.
