# Owner instruction 2026-11-21 — db-alignment becomes the main line (verbatim + approval)

Then the next decision: db-alignment has to become the main line, merged into people-slice-1 and later main. Otherwise the next task gets built on old code that still has the two heads and the old payroll. Want to do that next, or test it yourself first? what do you think of this

(I answered with a plan: merge origin/people-slice-1 into db-alignment, fast-forward people-slice-1 now, main only after owner sign-off. The owner approved that plan, which lifts the db-alignment-only branch rule for exactly steps 1-3 of it: merge, push people-slice-1. main stays untouched until the owner says so.)
