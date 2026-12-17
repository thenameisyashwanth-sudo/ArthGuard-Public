# ArthGuard V2 — Frozen API contract
**Version 2.0 • authoritative for both agents • additive to the original handbook**
Use this contract instead of earlier docs/contract.md and proposal endpoint sketches. Do not invent separate APIs for the four capabilities. Any schema change must be agreed by both members, committed to develop, and synced into all affected branches.

## 1. Local network and credentials
Backend http://localhost:8000; frontend http://localhost:5173. Allow the exact local frontend origin (and explicitly configured deployment origin) in CORS. Frontend .env.local: VITE_API_BASE_URL=http://localhost:8000. Backend .env only: BHARATGEN_API_KEY, BHARATGEN_BASE_URL=https://api-3cf4b59f.bharatgen.com/v1, BHARATGEN_MODEL=param2-embedding. Never place secrets in VITE variables. Frontend calls only backend. Use own account key if permitted; rotate any exposed key. No runtime model other than Param 2.

## 2. Endpoints
| Method / path | Request | Success |
|---|---|---|
| GET /api/health | None | 200 {"status":"ok"} (process liveness only; not upstream proof) |
| POST /api/extract | multipart/form-data field file | 200 {"text":"...","warnings":[]} |
| POST /api/audit | JSON, specified below | 200 AuditResponse |
| GET /api/evaluation | Optional if time permits | measured results JSON; otherwise load generated static artifact |

Extract PDF only (5 MB max, selected text); preserve readable paragraph/headings where possible. Return 400 for scanned/no usable text with paste fallback, 413 for oversized input. The frontend lets users inspect/edit extracted text before audit. No OCR or content-fetching URL endpoint.

## 3. Audit request
Required fields: source_text, target_text (nonblank strings), source_language, target_language (en or ta; English/Tamil pair). Optional document_type (government default; wikipedia; general), source_title, target_title, source_url, target_url, source_revision, target_revision (strings or null). URLs are provenance only; never fetch them. Only compare related documents at user direction. Optional section headings use line notation "## Heading" in pasted/extracted text; remove those lines from clause text and associate subsequent clauses until next heading. Unmarked text has null section. Do not use heading text as a clause. Fields in previous request remain accepted.

Illustrative synthetic request (UTF-8):
```json
{
  "source_text": "## Benefits\nThe scholarship amount is Rs. 50000.\nThe application fee is waived.",
  "target_text": "## நிதியுதவி\nஉதவித்தொகை ரூ. 5000.",
  "source_language": "en",
  "target_language": "ta",
  "document_type": "government",
  "source_title": "Synthetic demonstration notice",
  "target_title": "Controlled Tamil variant"
}
```
MVP app limits: 30 clauses and 20,000 characters per document, 5 MB PDF. These are application limits, not confirmed provider limits. Reject oversize (413); no silent truncation. Ask for a bounded excerpt when needed. Reject invalid/empty data (400/422). Do not promise whole-article audits.

## 4. Audit response
All core fields required; optional metadata may be null. All scores below are illustrative fixtures, not actual measured scores.
```json
{
  "document_type": "government",
  "source_language": "en",
  "target_language": "ta",
  "source_clauses": [
    {"id":"s1","text":"The scholarship amount is Rs. 50000.","section":"Benefits"},
    {"id":"s2","text":"The application fee is waived.","section":"Benefits"}
  ],
  "target_clauses": [
    {"id":"t1","text":"உதவித்தொகை ரூ. 5000.","section":"நிதியுதவி"}
  ],
  "similarity_matrix": [[0.95],[0.47]],
  "alignments": [
    {
      "source_id":"s1","target_id":"t1",
      "source_text":"The scholarship amount is Rs. 50000.",
      "target_text":"உதவித்தொகை ரூ. 5000.",
      "similarity":0.95,"status":"matched",
      "findings":[{"type":"AMOUNT_MISMATCH","severity":"high",
        "source_value":"50000 INR","target_value":"5000 INR",
        "explanation":"Comparable scholarship amount differs; review original clauses.",
        "rights_impact":"BENEFIT"}]
    },
    {
      "source_id":"s2","target_id":null,
      "source_text":"The application fee is waived.","target_text":null,
      "similarity":null,"status":"missing_target",
      "findings":[{"type":"MISSING_CLAUSE","severity":"medium",
        "source_value":null,"target_value":null,
        "explanation":"No confident counterpart found; check the complete versions.",
        "rights_impact":"BENEFIT"}]
    }
  ],
  "coverage": {
    "matched_count":1,"uncertain_count":0,
    "missing_source_counterpart_count":1,"extra_target_count":0,
    "source_total":2,"target_total":1,
    "reference_pct":50.0,"target_pct":100.0,
    "sections":[{"section":"Benefits","source_total":2,"matched_count":1,"reference_pct":50.0}]
  },
  "warnings":[]
}
```
Metadata echo optional: source_title/target_title/source_url/target_url/source_revision/target_revision. Frontend can retain request metadata locally if echo absent. Clause text must be original readable text, not generated translation. IDs s1..sN and t1..tM are stable within one audit. Matrix row order follows source_clauses; column order follows target_clauses. Values finite cosine in [-1,1]; use raw score for matching and rounded display only. No NaN.

Exactly one alignment row per source or target ID (one-to-one MVP). A paired row contains both IDs; unmatched rows contain null for absent id/text/similarity. Status enum: matched, uncertain (paired but ambiguous, including near-ties), missing_target (source only), extra_target (target only). Treat uncertain as REVIEW_REQUIRED, not confident factual findings or omissions. Initial alignment defaults (configurable; not validated): candidate gate 0.65, confident 0.80, margin 0.03. Maximize sum of (similarity - candidate gate), dummy score zero and forbid edges below gate. Paired rows below confident threshold or with a competing alternative within margin or better on either side are uncertain. Do not force pairs to satisfy coverage. A high-score matched row may still have findings. Unsupported facts are not certified equivalent.

## 5. Findings and rights-impact fields
Finding keys: type (enum), severity (high/medium/info), source_value and target_value (string or null), explanation (human-readable deterministic template), rights_impact (enum or null). Original evidence is supplied by parent alignment row.

Types: AMOUNT_MISMATCH, DATE_MISMATCH, NUMBER_MISMATCH, ELIGIBILITY_MISMATCH, MISSING_CLAUSE, EXTRA_CLAUSE, REVIEW_REQUIRED. Use MISSING_CLAUSE for source-only and EXTRA_CLAUSE for target-only even in Wikipedia mode; UI changes display label. No findings = no supported discrepancy detected, not equivalent. High for confidently comparable material amounts/deadlines/eligibility, medium for potential gaps/other conflicts, info for uncertainty/extra knowledge; rules are advisory. For Wikipedia/general, prefer medium for potential differences; rights_impact always null. For government, rights_impact values BENEFIT, OPPORTUNITY, ELIGIBILITY, OBLIGATION_SAFETY or null. Include only supported evidence; do not claim legal harm. Render no rights impact on uncertain evidence unless explicitly supported; safest null.

## 6. Python integration boundary
Yashwanth owns backend/app/verification/rules.py (stdlib only):
```python
def verify_pair(source_text: str, target_text: str,
                source_language: str, target_language: str) -> list[dict]:
    ...
def classify_rights(source_text: str | None,
                    target_text: str | None,
                    finding_type: str,
                    document_type: str) -> str | None:
    ...
```
verify_pair returns findings with rights_impact null initially. Hariprasad's orchestrator calls verify_pair only for matched rows. For uncertain rows attach REVIEW_REQUIRED, for unmatched attach MISSING_CLAUSE/EXTRA_CLAUSE. Call classify_rights for each supported finding, including unmatched, and set rights_impact. For Wikipedia/general ensure null and downgrade high to medium. Use dependency injection/mock verifier during isolated tests; do not commit a fake production rules.py or catch missing imports silently. Both functions must be present before integrated release.

## 7. Coverage invariants
M = number of matched rows, U = number of uncertain paired rows; missing_source_counterpart_count = source-only rows; extra_target_count = target-only rows. S=M+U+missing; T=M+U+extra. reference_pct=round(100*M/S,1); target_pct=round(100*M/T,1). Null if denominator zero. sections lists only marked reference sections, grouped by exact source heading; each count uses same rule, null when zero. No headings -> []. Discrepancy counts separate; a matched factual mismatch is still counted in M. Never display equity percentage as accuracy.

## 8. Errors and live/demo mode
400 invalid/empty or unreadable PDF; 413 app size/clauses limit; 422 schema; 502 upstream failure/malformed vectors/timeout after bounded retries (429 and 5xx handled); 503 missing key/config or missing verifier when live audit cannot be completed. FastAPI detail string or structured 422 detail is accepted. Never leak key, full upstream response or stack trace. Frontend must show actual error and retry/paste suggestion. Explicit fixture mode can use labelled synthetic responses. It must never auto-fallback after a live failure.

## 9. Model and evaluation artifacts
Only POST {BHARATGEN_BASE_URL}/embeddings body {"model":"param2-embedding","input":[...]} and Bearer authorization. Validate shape/count/index/non-finite values, normalize nonzero vectors, bounded retry and in-memory cache. Log purpose, inputs count, usage, elapsed time, status without secrets/full text.
Save evaluation/alignment/results.json and evaluation/verification/results.json; include dataset_id, sample_counts, calibration/held_out description, methods, TP/FP/FN and metrics, latency/usage if measured, limitations. Static ArthLab panel may read copied measured JSON in frontend/public/evaluation/; no invented scores. Mark missing results unavailable. No live stress API required.
