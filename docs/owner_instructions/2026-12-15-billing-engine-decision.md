# Owner decision 2026-12-15: billing engine (saved verbatim)

Context: Claude asked D1 "who runs the billing?": (a) Stripe Billing runs renewals, invoices, PDFs, tax and retries, Platform keeps a copy; (b) Platform builds its own invoicing and ledger and uses Stripe only to take cards (the docs/platform/MASTER.md C5 design). Claude recommended (a).

b

Interpretation recorded by Claude: D1 = (b). TruckERP Platform owns renewals, invoice numbering, ledger, receipts and PDFs; Stripe Payments only (hosted card entry, saved methods, off-session charges); Stripe Billing, Stripe Invoicing and the Stripe customer portal stay disabled, as C5 already specifies. Groundwork items 1-3 (single current-subscription rule, keep signup package, trial clock observation-only) not yet authorized by this answer.
