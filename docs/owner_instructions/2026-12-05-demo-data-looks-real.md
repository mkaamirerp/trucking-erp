# Owner instruction 2026-12-05 — Demo data looks real (no TEST- names)

Verbatim (owner, chat 2026-12-05):

> you need to rewrite the instructiins again I removed the test I said before we fill fields with real looking data
>
> `CLAUDE.md` still says test data should use "TEST-" names. Your change it

1. Remove the "use clearly marked names (`TEST-…`)" rule from CLAUDE.md (and the same line in tests/conftest.py and tools/run_tests.sh comments). Data on Demo must look real: real-looking names and every field filled; never `TEST-` names.
