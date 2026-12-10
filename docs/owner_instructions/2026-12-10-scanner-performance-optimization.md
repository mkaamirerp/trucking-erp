# 2026-12-10 — Scanner performance optimization (separate container, no Demo deploy without approval)

Verbatim:

> Proceed with performance optimization in a separate container.
>
> 1. Decode the image once and eliminate unnecessary temporary file reads and writes.
> 2. Eliminate duplicate perspective transformations.
> 3. Benchmark parallel OCR and parallel corner detection separately. Check CPU contention and concurrent user performance.
> 4. Instrument all 90 detection methods. Record which methods contribute successful candidates, their execution order, individual processing time and duplicate candidates.
> 5. Investigate staged detection with early acceptance only after reliable mathematical boundary validation. Preserve all existing detection methods as fallbacks.
> 6. Investigate lightweight orientation detection instead of performing four full OCR reads on every licence.
> 7. Investigate the larger outer box replacement rule. Explain its original purpose and why it overrides a correctly detected card.
> 8. Evaluate secondary mathematical validation, including perspective-aware aspect ratio, edge alignment and boundary completeness, before allowing candidate replacement.
> 9. Do not tune the algorithm specifically for licences 8, 10, 14 or 18.
> 10. Compare all 20 original photographs before and after every optimization. Report visual quality, cropping accuracy, orientation and processing time.
> 11. Distinguish PASS, REVIEW and genuine FAIL.
> 12. Do not deploy these optimizations to Demo until I approve.
>
> Our objective is to recover the original processing speed while retaining or improving V3 accuracy. Do not assume that 3.5 seconds is the lowest achievable processing time.
