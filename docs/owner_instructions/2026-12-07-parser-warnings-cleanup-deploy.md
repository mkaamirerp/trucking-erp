# 2026-12-07 — Parser follow-up: cleanup, two checks, warnings on screen, deploy

Verbatim:

> 1. Approved cleanup of applications 418–427 and their exact associated test-created tokens and outbox events only. Verify ownership before deletion. Do not touch genuine Demo records.
>
> 2. Check two remaining parser concerns:
> - Incorrect subfile lengths must not silently truncate the last field.
> - Issuing country and residential country are independent. Verify whether a difference should prevent date parsing.
>
> 3. Show parser warnings on the existing Onboarding and People licence screens. Informational only. No checkbox, blocking, identity matching or additional approval step.
>
> 4. Deploy to Demo and let me verify through the browser.
>
> 5. Record the existing onboarding test cleanup problem in TODO.md for later. Do not fix the entire test suite now.
>
> Targeted tests only. No unrelated changes. Stop for my visual acceptance.
