# Owner instruction 2026-12-15: SSM duplicate cleanup (saved verbatim)

Context: Claude compared (fingerprints only) the four keys present in both /truckerp/prod/platform/ and /truckerp/prod/shared/: JWT_SECRET and OPENAI_EXTRACTION_MODEL identical; SMTP_USERNAME and SMTP_PASSWORD differ (platform copy 2026-03-05, older, unused; both containers load the shared copy). OPENAI_API_KEY (shared) ends with one trailing newline. Suggestion: delete the four platform copies (one home per key) and re-save OPENAI_API_KEY without the trailing newline.

ok do it with your sugesstion with my approval
