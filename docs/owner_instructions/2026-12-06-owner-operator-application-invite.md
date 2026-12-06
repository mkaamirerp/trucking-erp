# Owner-Operator application invitation (owner, 2026-12-06)

Owner, verbatim:

> OK lets add one more OO in it as you know our application is dynamic it populate based on application it is one application only show what we want for that application correct

> yes correct now check is our application dynamic or we have seprate 10 application .py

> can we add Driver  and Owner Operatot in invite link

> ok lets do it

Approved scope: add Owner-Operator immediately below Driver in the existing invitation options. Driver track covers Company Driver and Driver Inc.; Owner-Operator has a distinct application track, not a new occupational role. Reuse the same invitation token, application model, save/submit/review/approval engine and conditional sections. Preserve existing applications and roles. Detailed OO fields, non-driving owner role handling, equipment intake/approval and portal are subsequent decisions. Do not send live applicants to the existing generic non-driver form as if the OO application were complete; keep sending gated until the appropriate application is ready. No changes to compensation, Fleet, Dispatch, access or database schema authorized by this invitation decision.

Implementation guard: current APPLICATION_TYPES and JOB_ROLE_CODES are coupled; adding a type must not create a job role. Current applicant page and backend also branch on DRIVER exactly. Review all consumers and propose the minimal compatible separation before editing shared contracts; do not bypass driver eligibility, document checks or final approval. Validate on Demo via screens before acceptance.
