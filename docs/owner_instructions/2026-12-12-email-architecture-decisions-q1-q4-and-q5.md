# Owner instruction 2026-12-12 — Email architecture decisions Q1-Q4 and question Q5 (database architecture)

Saved verbatim before work started (CLAUDE.md rule). Architectural Q&A only: no runtime code, no migrations, no push, no deploy.

---

We have completed the first four architectural decisions.

**Q1 — Unified email infrastructure:** Consolidate now while we are still in development. Preserve existing RC intake functionality and data, but eliminate unnecessary duplicate mailbox infrastructure.

**Q2 — Master company mailbox:** One verified master mailbox serves all seven modules by default. Additional departmental mailboxes are optional.

**Q3 — Isolation:** Platform email, signup identity and tenant business email remain independent. No unauthorized fallback or cross-tenant access.

**Q4 — Automatic provider discovery:** The user enters their email address. The system automatically discovers the provider and connection settings using DNS, Autodiscover, Autoconfig and known provider configurations. Manual configuration is a last resort.

Our product principle is: Design the frontend for a three-truck owner-operator and the backend for a 200-truck enterprise.

**Q5 — Based on your investigation reports A, B, C and D, propose the best database architecture.**

Consider all three generations of the existing implementation.

Answer the following:

1. Which existing email tables should we retain?
2. Which tables should we consolidate?
3. Which tables should eventually be retired?
4. What should be the single source of truth for mailbox identity and configuration?
5. How should SMTP, IMAP and OAuth connections relate to a mailbox?
6. How should the master mailbox and optional module overrides be stored?
7. How should mailbox permissions integrate with the existing People and RBAC architecture?
8. How can we preserve all existing Gmail, Microsoft, IMAP and RC intake functionality?
9. Which valuable features from your latest implementation should we retain?
10. How would you address the database and security defects identified in Report B?
11. What migration sequence would you recommend?
12. What are the risks, alternatives and regression implications?

Provide an existing-versus-proposed database relationship diagram, table comparison and your recommended architecture with detailed reasoning.

Do not simply agree with our previous suggestions. If you identify a better technical approach, explain it and support it with repository evidence.

The RC intake project remains on hold, but its foundation must be preserved.

This is architectural Q&A only. Do not modify runtime code, execute migrations, push or deploy anything.

Present your recommendation. We will review it together before making the final decision.
