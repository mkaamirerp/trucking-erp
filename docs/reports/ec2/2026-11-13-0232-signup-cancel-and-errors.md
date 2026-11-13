# Signup page: cancel redirect and visible errors
Branch people-slice-1, commit in git log "Signup page: cancel goes home with a notice; every signup error is shown". Frontend only; nginx rebuilt, api unchanged.
- **Cancel:** after POST /cancel-signup succeeds the page leaves for `/` (replace) and the landing page shows "Signup cancelled. You can start again any time." once (a reload does not repeat it). A failed cancel stays on the page and shows the error.
- **Errors never silent:** the message box is now `role="alert"` and scrolls into view (it sat below the long form, so errors looked like a no-op). `signup()` errors now carry the HTTP status; 403 "Please start from the link we emailed you" and 400 "session expired" add a "Start again" button to `/workspace-intake`; 409 slug taken shows its message.
- **Buttons checked:** Send OTP, Resend code, Verify, Cancel all surface errors (resend/verify 400 expired also returns to the form); Back makes no request.
- **Tests:** new `SignupPage.errors.test.tsx`, 7 passed (cancel redirect + notice, failed cancel, /signup 403/400/409 shown, Start again, resend expired returns to form). Type-check: no new errors (existing unrelated ones remain). Bundle contains the notice; home 200.
- **Not done:** no live browser click-through (no browser here); signup page "Resume" legacy code (calls a /resume-signup endpoint that no longer exists) left as is.
Decisions: none.
