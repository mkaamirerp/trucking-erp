# Owner instruction 2026-12-14 — Proceed with Company Email OAuth implementation

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-oauth-sending.md.

---

Proceed with Company Email OAuth implementation.

1. Create a separate Google OAuth integration for outgoing
   email using a dedicated Google Cloud project for Demo.
   Do not modify the existing inbound OAuth integration.

2. Implement Microsoft Graph outgoing email.

3. Preserve the existing automatic provider detection and
   SMTP functionality for all other compatible providers.

4. Follow the original approved visual design exactly.

5. Build both frontend and backend now. Do not wait for
   Google or Microsoft credentials to begin development.

6. Give me the exact Google and Microsoft callback URLs
   so I can configure both providers.

7. Prepare the SSM parameter names and provide instructions
   for entering credentials securely. Do not request
   secrets through chat.

8. Show me the proposed IAM permissions and confirm whether
   they affect Demo only or shared production infrastructure
   before applying them.

9. Demo frontend and API rebuild and deployment are
   authorized once the implementation is ready and the
   required infrastructure changes have been approved.

10. No production changes or legacy infrastructure removal.

11. Preserve mailbox independence, tenant isolation,
    routing, permissions, encryption and delivery history.

12. Test existing SMTP functionality for regressions.
    Do not report OAuth as complete until real authentication
    and outgoing delivery have been verified.

Tell me what I need to do in Google Cloud and Microsoft
Entra while you build the application.
