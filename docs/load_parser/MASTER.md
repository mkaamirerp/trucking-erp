# Load Parser (Rate Confirmation) — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Parser extracts proposed commercial data but does not own final approved Load/Rate Confirmation business truth. Only authorized owning Load services confirm promoted values; maintain revision and historical evidence, avoid competing write paths and enforce tenant, authorization and workflow state.



**Status:** Completed module. This file describes what the code **does** (checked against `people-slice-1`, 2026-11-16) and the rules it follows. It replaces every other doc in `docs/load_parser/` (git history only). Load / dispatch rules that use the parser output live in [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.

---

## 1. One parser

- **One public entry point:** `parse_pdf_bytes_to_load_document_response` in `app/services/load_document_product_parser.py` (implementation: `load_document_parse_rate_con.py`). Every caller uses it; no second parser.
- **Callers:** New Load upload `POST /api/v1/loads/parse-document` (via `load_document_parse_orchestrator.py`), draft upload `POST /api/v1/load-workspace-drafts/{id}/parse-document`, email intake (`email_engine/intake_service.py`), re-parse (parked).
- **The parser never writes a load.** It returns `LoadDocumentParseResponse` (fields + warnings + `context`) to fill the form; the dispatcher reviews and clicks Create load.
- One shared engine with document profiles: Rate Confirmation is the first. Fuel / toll documents use their own profiles and contracts; they must not fork this pipeline.

---

## 2. What happens to a PDF (in order)

1. **Safety gate** (`load_parser_pdf_safety.py`): pypdf must open it; PDFs with active content are rejected. Not an antivirus.
2. **Page check** (`load_parser_pdf_acquisition.py`): each page is "has real text" or "needs OCR".
   - **Digital** PDF → continue.
   - **Scanned** (every page is an image) → OCR with `pdftoppm` + Tesseract (`load_parser_pdf_ocr.py`), then continue with the OCR text.
   - **Mixed** (some text pages, some image pages) → **stop**: "OCR required", no AI call.
3. **Same-file check before AI** (`load_parser_duplicate_precheck.py`): SHA-256 of the PDF against PDFs already saved on loads in this company. Match → **stop** with a duplicate review (shows the existing load, its trip and driver). No AI call. A re-saved PDF with different bytes is not caught here.
4. **Our-company exclusion** (`load_parser_tenant_identity_exclusion.py`): the company's own name / profile values are sent to the AI as "this is us, never the broker or a stop" — built at runtime from the company's own `company_profile`; nothing hard-coded.
5. **AI call** (one call):
   - Digital: the **original PDF file** + field rules + exclusion + output schema. Locally extracted text is **not** also sent (duplicate evidence broke layout — see §6).
   - Scanned: OCR page text + rules + schema (no PDF file).
   - Field rules = **`app/contracts/TruckERP_Rate_Confirmation_AI_Handoff_Contract_v2_FULL.json`** — the one instruction contract the AI follows (equivalences like FTL = Full Truckload, PO # = load #). Loaded as-is (`load_parser_rate_con_field_rules.py`); do not rebuild rules in Python.
6. **Map + check** (`load_parser_semantic_to_product.py`, `load_parser_mechanical_validation.py`): map AI output to form fields, then mechanical checks only — shape cleanup, our-company exclusion, number / date / stop-sequence sanity, "value not found in the document" warnings. No re-ranking or guessing of broker / rate.
7. **Broker match** (`_canonicalize_broker_snapshot_from_tenant_registry`): match the broker name / alias to the company's broker list.
8. **Broker load # duplicate** (`load_rate_confirmation_duplicate.py`): same broker load # (spaces and dashes ignored) on another load —
   - same broker → **hard stop** (duplicate review, form not filled);
   - different / unknown broker → **warning** only, form filled.
9. Response returned with `context`: `llm_provider`, `llm_model`, timing (`openai_ms`, `server_parse_ms`), `semantic_outcome` (e.g. `blocked_ocr_required`, `blocked_duplicate_review`, `skipped_missing_client`).

---

## 3. AI provider

| Setting (SSM → `/run/secrets/truckerp.env`) | Meaning |
|---|---|
| `LOAD_PARSER_LLM_PROVIDER` | `openai` (code default) or `anthropic` |
| `ANTHROPIC_API_KEY`, `LOAD_PARSER_ANTHROPIC_MODEL` | default model `claude-haiku-4-5-20251001` |
| `OPENAI_API_KEY`, `OPENAI_EXTRACTION_MODEL` | default `gpt-4o-mini` |
| `LOAD_PARSER_REASONING_EFFORT` | GPT-5 only; default `high` |

Switch = change env + restart API; the pipeline is the same. Code: `load_document_parse_semantic_llm.py`. Provider errors return 503 with an operator message. No API key → form comes back empty with a "skipped" warning (no crash).

---

## 4. After the parse (where the result goes)

**Currency (owner 2026-12-05; built 2026-12-06):** the parser reads the rate confirmation's currency and fill the CAD / USD dropdown next to the rate, leaving it empty when not found. Rule: [Load MASTER §0.5](../load_trip/MASTER.md).

- **Create load** (load page or draft promote): the load is created `ready`; the PDF is stored as `load_commercial_evidence` (`evidence_kind = rate_confirmation_pdf`) with **`accepted_parse_json`** = the parser JSON with the dispatcher's corrections. That JSON is the baseline for any later comparison.
- **Email intake:** parses the attached PDF and puts the email thread in **needs review** with the parse detail. It never creates a load by itself. Exact duplicate PDFs in a thread are flagged.
- **Revised rate con:** Upload Revised RC on the load keeps every PDF (load_trip MASTER §0.6).
- **Re-parse:** built but **parked** (`REPARSE_UI_ENABLED = false`). Endpoints `POST /api/v1/loads/{id}/rate-confirmation-reparse` and `/save` exist: the revised PDF's text (never the file) is compared with `accepted_parse_json`; only changed fields are proposed; a signed integrity token ties the proposal to the uploaded PDF. Rules: load_trip MASTER §0.6.

---

## 5. Load Lab — legacy, to be removed

- `/loads/lab` is an **older, separate test pipeline** (own prompts, no OCR, never creates loads). It is **not** the parser; production behaviour is §2 only. **Owner decision 2026-11-16: remove it** — tracked in `TODO.md` (Load Lab removal). Do not build on it.
- Test fixtures used by the **production** parser tests live in `docs/fixtures/load_lab/` (2 synthetic PDFs + expected responses) — keep them (rename when Lab is removed).

---

## 6. Regression cases (never regress)

- **TQL PO 34307972** (`TQLRC.pdf`, SHA-256 `05849ad1a1256eff16b7cc117d0b694c55e1b599d9ad6e0da3ba36a2ee8c8b89`): JD FACTORS (Mississauga) is the factoring company and must **never** be pickup or delivery. Sending PDF + flattened text together broke this — hence "PDF only" for digital files.
- Armstrong rate con (`docs/_review/fixtures/pdf/Armstrong.pdf`) is used by parser tests.

---

## 7. Not built (design ideas only)

- Background parse jobs (parse in a queue instead of during the upload request).
- Merging several documents (RC + BOL + amendments) into one load candidate.
- A dispatcher "I verified this" acknowledgement on Create load — tracked in `TODO.md`.

---

## 8. Known code issues (tracked in `TODO.md`, report-first)

- `load_parser_mechanical_validation.py` docstring says "not wired into production" — it is (§2 step 6).
- `load_rate_confirmation_duplicate.py` docstring says it also checks the exact PDF hash — it only checks the broker load # (the PDF hash check is `load_parser_duplicate_precheck.py`).
