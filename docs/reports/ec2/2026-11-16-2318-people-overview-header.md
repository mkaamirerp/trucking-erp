# People overview header tweak (branch people-slice-1, frontend only)
- Removed the line "One place to manage everyone in the company..." from the overview.
- Title block and the hero card ("Maintain universal person data here...") now sit side by side at the top (wraps on narrow screens).
- Verified: no tsc errors in the file, vite build OK, nginx image rebuilt and restarted, pruned, demo /operations/people 200. Not checked in a browser.
- Decision: I read "both on top next to each other" as title + hero text side by side; say if you meant the hero text and the buttons.
