# Owner instruction 2026-12-03 — item 8a: compensation MUST_FIX; pre-8b auto-ignore

Verbatim:

```
Owner rule: this work order only fixes bugs; design decisions come from the design docs (latest:
004cd16 hiring stages, e02fa54 three driver types) and are final.
For 8a: the hiring stages require complete compensation before the final approval, so change
compensation (incl. pay frequency, rates, deductions) from IGNORABLE to MUST_FIX in the approve check.
Keep everything else as built. Your open questions 1-9 go to the design discussion; keep today's
behaviour for those checks until answered. Also: until 8b exists, do not refuse for the two
ignorable items (emergency contact, requested document not uploaded) — record them as auto-ignored
"pre-8b" in the approval audit row.
Basic test, commit, push, rebuild, prune, short report, stop.
```
