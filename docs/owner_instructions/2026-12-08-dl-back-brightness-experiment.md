# 2026-12-08 — Brightness / gamma experiment on app 416 back (IMG_8820.jpg)

Verbatim:

> Before implementing option A or B, perform this controlled experiment on IMG_8820.jpg from application 416.
>
> Keep the existing OpenCV engine and all detection thresholds unchanged.
>
> Use the existing 1544-pixel detection copy and test:
>
> 1. Original brightness — baseline.
> 2. Brightness reduced to 80%.
> 3. Brightness reduced to 60%.
> 4. Brightness reduced to 40%.
> 5. Gamma correction.
>
> Apply adjustments before HSV conversion and corner detection.
>
> Once corners are confirmed, transfer their coordinates to the untouched original image and perform the existing perspective correction.
>
> For each trial, show:
> - Detection working image.
> - Detected four corners.
> - Actual final crop.
> - Detected ratio.
> - Confirmed card area percentage.
> - Detection method.
>
> Do not modify production code, save changes to the application, or deploy anything. Temporary experiment only.
>
> Show me the actual images, not just a report.
