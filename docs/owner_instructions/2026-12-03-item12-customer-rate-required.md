# Owner instruction 2026-12-03 — Good-base item 12

Verbatim:

```
TASK: Good-base item 12: customer rate required, entered by a person. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md
(item 12), docs/load_trip/MASTER.md (rates: owner rule 2026-12-02). Save this instruction verbatim in
docs/owner_instructions/ with an INDEX row BEFORE starting. No assumptions: stop and ask if anything differs.
Read every test file before running it on demo.

OWNER RULE: on the first parse of a rate confirmation customer_rate is EMPTY — never filled by the parser or
from the RC rate. The person processing the load must enter it; creating a load without it is an error.
Later it can be changed but never cleared.

CHANGES
1. app/services/loads.py: delete _fill_customer_rate_from_rc and both calls (~567 create, ~1350 update).
2. Create load (every path that creates a Load: manual create, parser/workspace promote, any other — list them):
   customer_rate missing -> 422 with a field error on customer_rate.
3. Update load: customer_rate sent as null/empty -> 422 ("customer rate cannot be cleared"); a new value is fine.
4. Parser output (app/schemas/load_document_parse.py and the parser itself): customer_rate is never filled from
   the document; check the parser code does not set it, fix if it does.
5. Workspace drafts (before a load exists): may a draft be saved without customer rate? Do NOT decide —
   keep today's draft behaviour and list it as an owner question in the report.
6. Zero: the schema allows 0 (ge=0). Keep it; list "is 0 a valid customer rate?" as an owner question.
7. Frontend: the load create/edit form must show customer rate empty on a fresh parse (no prefill from
   rate) and show the field error. Small change only; otherwise report.
8. tests/test_load_money_audit_atomicity_issue26.py: rewrite the xfail customer_rate part to the new rule
   (clearing -> 422, nothing changed) and remove the xfail.

BASIC TEST (rolled-back transactions on demo or --throwaway where rows are deleted; no item 15 files)
(1) create without customer rate -> 422; (2) create with it -> saved, not equal to rate unless typed so;
(3) update to a new value -> saved; (4) update to null -> 422, unchanged; (5) parser result has no customer
rate. Web build must succeed.

DONE
Mark item 12 DONE (or PARTIAL with owner questions) in the work order. You are authorized to git commit and
git push to main. Rebuild API and web, docker image prune -f, confirm containers have the new code.
One short report, then stop.
```

## Owner answer 2026-12-03 (verbatim)

```
Forget the Load Inbox for now: do not change POST /email-threads/{id}/create-draft-load or its page at all.
Add a note under item 12 in the work order: "Load Inbox draft-load path not covered by the customer-rate
rule — revisit when the inbox is redesigned". Apply the rule to the other paths (manual create, workspace
promote, updates), fix the two extra copies you found (load_workspace_draft_mapper.py ~277 and the web parse
code), force the parser's customer_rate to empty, then finish item 12.
```

## Owner answer to Q1/Q2, 2026-12-03 (verbatim)

```
Q2: 0 is NOT valid — customer rate must be > 0 (422 otherwise), on create and update. Docs updated (e83490a).
Q1: drafts may be saved without customer rate; the error stays at Create load.
Fix the message: when a load with no customer rate is saved without one, say "Customer rate is required"
(not "cannot be cleared"). Add the 79 failures + 10 errors in the old load/trip tests to item 15 (file list).
Test, commit, push, rebuild, prune, mark 12 DONE, short report, stop. Then start item 13.
```
