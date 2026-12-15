# Owner instruction 2026-12-15: load SSM secrets literally (saved verbatim)

Context: Claude found the start scripts source /run/secrets/truckerp.env with `set -a; . file`, so COMPANY_SMTP_FROM_NAME (a value with a space; the key itself is unused since em01) printed "Logistics: command not found". Fix 1 = load KEY=value lines literally in both start scripts, then rebuild and restart the API and the email worker on Demo. SSM values and the old COMPANY_SMTP_* parameters stay untouched.

yes fix 1
