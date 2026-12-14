# Company Email: sign in with Google / Microsoft (sending only): setup for Demo

Owner instruction: `docs/owner_instructions/2026-12-14-oauth-implementation-go.md` (supersedes followup-cleanup item 6).
Scope: **outgoing mail only**. The old inbound OAuth (`gmail_oauth.py`, `microsoft_oauth.py`, `/admin/email-config/...`) is untouched and uses different credentials.

## 1. Exact callback (redirect) URLs

| Provider | Redirect URI to register |
|---|---|
| Google | `https://truckerp.me/api/v1/email/oauth/google/callback` |
| Microsoft | `https://truckerp.me/api/v1/email/oauth/microsoft/callback` |

One fixed URL per provider (no wildcards). The company is carried inside a signed, 10-minute state, not in the URL. `truckerp.me` is served by the same nginx and its certificate covers it (`*.truckerp.me` and `truckerp.me`).

## 2. Google Cloud (a NEW project used for Demo only)

1. Create a new project (for example `truckerp-demo-email-sending`). Do not reuse the project that holds the inbound client.
2. APIs and services, Library: enable the **Gmail API**.
3. Google Auth platform (OAuth consent screen): user type **External**, app name, support email, and the authorised domain `truckerp.me`.
4. Data access (scopes): add exactly `openid`, `email` and `https://www.googleapis.com/auth/gmail.send`. Nothing else. (`gmail.send` is a *sensitive* scope, not a restricted one: no paid security assessment.)
5. Audience: leave in **Testing** and add every Google address you will test with as a **test user** (up to 100). In Testing mode Google expires refresh tokens after 7 days; the page then shows "sign in again". Publishing the app and Google's verification lift this (free, takes days to weeks; needs a privacy-policy URL, a verified domain and a short demo video).
6. Clients, Create client: type **Web application**; Authorised redirect URI = the Google URL above. Download or copy the **client ID** and **client secret**.

## 3. Microsoft Entra (a NEW app registration)

1. Entra admin centre, App registrations, New registration. Name `TruckERP Demo Email Sending`. Supported account types: **Accounts in any organizational directory and personal Microsoft accounts**.
2. Redirect URI: platform **Web**, the Microsoft URL above.
3. API permissions, Add, Microsoft Graph, **Delegated**: `Mail.Send`, `User.Read`, `offline_access` (and `openid`, `profile`, `email`). Do not add any `Mail.Read*`. You do not need to click "Grant admin consent" for your own tenant; other companies' admins may be asked to approve on first use.
4. Certificates and secrets, New client secret. Copy the **Value** at once (it is shown only once). Note its expiry date; a new secret is needed before then.
5. Copy the **Application (client) ID** from Overview.
6. Optional later: publisher verification (free Microsoft AI Cloud Partner Program account) removes the "unverified" warning for customers' administrators.

## 4. SSM parameter names (Demo only; nothing is under `platform/` or `prod/`)

Region `us-east-1`. Type **SecureString**. The API and the email worker read them at run time with `EMAIL_SSM_ENV=demo`.

| Parameter | Value |
|---|---|
| `/truckerp/demo/email-oauth/google/client_id` | Google client ID |
| `/truckerp/demo/email-oauth/google/client_secret` | Google client secret |
| `/truckerp/demo/email-oauth/microsoft/client_id` | Application (client) ID |
| `/truckerp/demo/email-oauth/microsoft/client_secret` | client secret **Value** |
| `/truckerp/demo/email-oauth/microsoft/authority` | optional; default `common` (do not set unless told) |

A provider's sign-in button appears on the page only when both of its parameters exist (the page checks every minute at most). With neither set, the page behaves exactly as before (password only).

### Entering the secrets without sending them through chat

Either (a) AWS Console, Systems Manager, Parameter Store, **Create parameter**, Type **SecureString**, paste the value; or (b) on this server run the helper, which asks for each value with hidden input (nothing is echoed, stored in shell history or written to disk):

```
! scripts/email_oauth_put_demo_credentials.sh google
! scripts/email_oauth_put_demo_credentials.sh microsoft
```

It writes only the two parameters of that provider, only under `/truckerp/demo/email-oauth/`, and refuses anything else. It uses whatever AWS identity the shell has (the EC2 role may not be allowed to write there; then use the console).

## 5. IAM

* **Reading** the four parameters: already allowed. Checked read-only on 2026-12-14: `GetParameter` on `/truckerp/demo/email-oauth/...` answers *ParameterNotFound* (not AccessDenied) for the EC2 role, and the ten existing mailbox credentials under `/truckerp/demo/tenants/1/mail/` are already readable and writable. **No IAM change is needed for OAuth to work.**
* **Refresh tokens** are stored exactly like passwords, under `/truckerp/demo/tenants/<id>/mail/<mailbox>/<generation>`; a rotated Microsoft token adds a new *version* of the same parameter (`ssm:PutParameter` with overwrite, on the same prefix).
* **Optional tightening** (already prepared in `IAM_DEMO_EMAIL_CREDENTIALS.json`, not applied): allow `ssm:PutParameter/GetParameter/DeleteParameter/AddTagsToResource` on `parameter/truckerp/demo/tenants/*/mail/*`, and Deny the same on `parameter/truckerp/prod/tenants/*`. Proposed addition for this feature: allow `ssm:GetParameter` on `parameter/truckerp/demo/email-oauth/*`. All of it is scoped to the **demo** prefix; none of it touches `/truckerp/prod/...` or the platform secrets. Applying it needs IAM rights this server does not have, so it would be applied by you in the console.

## 6. Costs and approvals

* Google Cloud project, Gmail API, Entra app registration: free. No per-message fee from either provider at this volume.
* Google: Testing mode needs nothing; real customers need free verification of the sensitive scope (see step 5 of section 2).
* Microsoft: customers' administrators may need to approve the app once; publisher verification avoids the warning.
* Provider send limits: about 500 messages a day for a consumer Gmail address, about 2,000 for Google Workspace, about 10,000 a day (30 a minute) for Microsoft 365. TruckERP's own limits per mailbox stay below these (Google 20 a minute / 450 a day, Microsoft 20 a minute / 1,000 a day).

## 7. What the code does (for reviewers)

* `app/services/email_send/oauth.py`: app credentials from SSM, signed state, authorize URL, code exchange, identity check, token refresh.
* `app/services/email_send/oauth_transport.py`: Gmail API (`users.messages.send`) and Graph (`/me/sendMail`) senders with the same open / rcpt / data phases as SMTP, so the worker, the activation test and the Test button share one code path.
* A sign-in is accepted only if the account that signed in owns the address typed on the page, the send permission was granted, and a refresh token was returned. The account is then tested with a real message to itself and activated only if that worked (same lifecycle as a password account: a failed test never replaces a working configuration).
* Failure handling is unchanged: a revoked sign-in blocks that account's mail (never rerouted to another address), shows "sign in again" on the page and in Action Required.
* Inbound stays independent and inactive: no read scope is ever requested.
