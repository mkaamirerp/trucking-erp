# People overview tiles open the directory filtered (branch people-slice-1, frontend only)
- Bug: Suspended tile opened the whole directory (unfiltered), so it listed the active user.
- Fix: Active and Suspended tiles now open /operations/people/directory?status=ACTIVE|SUSPENDED; the list reads ?status= as its starting Lifecycle filter (DISABLED also turns on "include disabled").
- Verified: no tsc errors in touched files, vite build OK, nginx rebuilt/restarted/pruned, URL returns 200. Not checked in a browser.
- Note: the tile count and the list use the same data, so a count of 0 now shows an empty list.
