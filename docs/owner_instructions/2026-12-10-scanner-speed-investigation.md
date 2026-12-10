# 2026-12-10 — Scanner speed: investigate before changing anything

Verbatim:

> There is another regression: scanner processing was noticeably faster before our three-day sandbox experiments and subsequent V3 implementation.
>
> Investigate performance using Git history.
>
> Compare three versions:
> - Original fast scanner before the sandbox changes.
> - Current Demo V3 scanner.
> - New universal scanner.
>
> Use identical original photographs, identical hardware and identical image resolutions.
>
> Measure each processing stage separately in milliseconds, including upload, decoding, preprocessing, corner detection, corner refinement, perspective correction, enhancement, OCR and preview generation.
>
> Check for duplicate processing, unnecessary loops, repeated resizing, multiple perspective transformations and redundant API calls.
>
> Identify the exact commit and processing stage responsible for the slowdown.
>
> Do not reduce image quality or remove working detection logic just to improve speed.
>
> Report the findings before making performance changes.
