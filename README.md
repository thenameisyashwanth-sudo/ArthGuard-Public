# ArthGuard — Multilingual Information Integrity & Equity Audit

> **Your language should not determine what information, knowledge, or access to rights you receive.**

ArthGuard is an evidence-based multilingual auditing platform built for the **BharatGen Embeddathon (IIT Bombay, 2026)**. It aligns English and Tamil document excerpts using **BharatGen `param2-embedding`**, verifies structured amounts, dates, numbers, and eligibility conditions using deterministic Python verification rules, computes directional semantic coverage, and highlights conservative citizen rights-impact indicators for public notices.

---

## Indian Context & Problem Statement

In India, citizen-facing welfare schemes, scholarship notifications, municipal advisories, and public examinations are frequently published in both English and regional Indian languages (such as Tamil). Even when translations carry high overall semantic proximity (`> 0.90` cosine similarity), critical numerical or legal details can diverge silently across versions—such as reduced benefit amounts (`Rs. 50,000` vs `ரூ. 5,000`), shifted deadlines, inverted eligibility rules, or omitted fee waivers. Independently authored regional Wikipedia articles likewise differ in encyclopedic depth rather than containing literal translation errors.

**Solution:** ArthGuard separates *semantic clause alignment* (powered by BharatGen `param2-embedding`) from *deterministic factual verification* and *directional coverage reporting*, surfacing side-by-side original textual evidence for human review without hallucinating legal verdicts.

---

## Architecture & Core Features

- **Frontend (`frontend/`):** React 19, Vite 6, TypeScript 5.7, Tailwind CSS 3, Recharts 2, Lucide React icons, Vitest + Testing Library. Zero AI models or secrets reside in the browser.
- **Backend (`backend/`):** Python 3.12, FastAPI, HTTPX (`Param2Client` with batch size 16, LRU cache 512, bounded retry/backoff, and L2 normalization), PyMuPDF (`extract_pdf`), NumPy + SciPy (`cosine_matrix` + Hungarian `assign_matches` with explicit dummy unmatched options and `[0.65, 0.80, 0.03]` defaults), and Python stdlib deterministic verification (`backend/app/verification/`).

### Five Connected Workspace Views

1. **ArthAudit:** Pasted text or selectable-text PDF extraction (`POST /api/extract`), bilingual English↔Tamil clause alignment (`POST /api/audit`), interactive cosine similarity heatmap, missing/extra clause detection, discrepancy cards (`AMOUNT_MISMATCH`, `DATE_MISMATCH`, `NUMBER_MISMATCH`, `ELIGIBILITY_MISMATCH`, `REVIEW_REQUIRED`), and Confirm/Dismiss reviewer dispositions.
2. **ArthEquity:** Directional coverage estimates (`Language Equity Index = 100 × M/S`, `Reverse coverage = 100 × M/T`), `## Heading` section-level coverage, uncertain/unmatched counts, and Wikipedia-mode knowledge-gap labels.
3. **ArthRights:** Advisory government-only potential citizen impact indicators (`BENEFIT`, `OPPORTUNITY`, `ELIGIBILITY`, `OBLIGATION_SAFETY`) strictly disabled (`null`) in `wikipedia` and `general` modes.
4. **ArthLab:** Evaluation dashboard displaying measured held-out alignment and document-level hybrid results via `GET /api/evaluation` (or `"Evaluation pending"` when artifacts await execution), alongside the §8 preliminary cosine similarity reference table.
5. **Evidence Report:** A4 print-ready evidence dossier capturing provenance, coverage, original bilingual clause evidence, reviewer dispositions, and system limitations.

---

## Complete Setup & Execution Instructions

### 1. Backend (`backend/`)

From the repository root in Windows PowerShell:

```powershell
uv venv backend/.venv
uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements.txt
copy backend\.env.example backend\.env   # Set BHARATGEN_API_KEY locally; never commit backend/.env
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify health and evaluation routes:

```powershell
curl.exe -i http://127.0.0.1:8000/api/health
curl.exe -i http://127.0.0.1:8000/api/evaluation
```

*(Operational limits per [API Contract](docs/API_CONTRACT.md): `5 MB` selectable-text PDFs on `POST /api/extract`; `20,000` characters and `30` clauses per document on `POST /api/audit`. Missing keys/verifiers return HTTP `503`; upstream failures return HTTP `502`.)*

### 2. Local Segment Preview Utility

```powershell
.\backend\.venv\Scripts\python.exe -X utf8 -m backend.app.semantic.preview_segments
```

Paste text, then enter `/run` on its own line (or pass two UTF-8 file paths `source.txt target.txt`). Runs locally without an API key.

### 3. Frontend (`frontend/`)

```powershell
cd frontend
npm ci
copy .env.example .env.local   # Sets VITE_API_BASE_URL=http://localhost:8000
npm test
npm run build
npm run dev
```

Open `http://localhost:5173`. Demo Mode works offline with clearly labelled synthetic fixtures; Live API mode calls the backend explicitly and never falls back silently to Demo Mode on failure.

---

## BharatGen `param2-embedding` Model Calls

`param2-embedding` is the **only AI model** used anywhere in ArthGuard:

- **Endpoint:** `POST {BHARATGEN_BASE_URL}/embeddings` (default `https://api-3cf4b59f.bharatgen.com/v1`), JSON `{"model": "param2-embedding", "input": [...]}`, Bearer authentication via server-side `BHARATGEN_API_KEY`.
- **Runtime Audit (`POST /api/audit` in [param2.py](backend/app/semantic/param2.py)):** Embeds source + target clauses in batches of up to 16 after deduplication and in-memory LRU caching; enforces `2048`-dimensional finite non-zero vectors, restores index order, L2-normalizes, and logs counts, latency, and provider usage without exposing secrets.
- **Evaluation Runners (`--live` opt-in only):**
  - [evaluation/alignment/run.py](evaluation/alignment/run.py): embeds `source_clauses + target_clauses` for alignment P/R/F1 and omission recall.
  - [evaluation/verification/baseline_evaluate.py](evaluation/verification/baseline_evaluate.py): resolved 240 unique texts across 15 requests (`4,966` tokens, `2048`-dim) for the Y2.2 paired-clause similarity baseline.
  - [evaluation/verification/hybrid_evaluate.py](evaluation/verification/hybrid_evaluate.py): executes `build_audit()` end-to-end (`segment_document` parity + `Param2Client` + `assign_matches` + `verify_pair` + `classify_rights`).

---

## Languages Actually Tested

- **Live UI & end-to-end API audits tested:** English (`en`) → Tamil (`ta`) and Tamil (`ta`) → English (`en`) across `government`, `wikipedia`, and `general` document modes, including Unicode digits, Indian currency formatting (`₹50,000`, `ரூ. 50,000`, `Rs. 50000`, `INR 50,000`), Tamil month names, bilingual eligibility cues, abbreviation/initial preservation (`U. V.`, `C. W.`, `கி.மு.`, `கி.பி.`), and selectable-text EN/TA PDF extraction.
- **Benchmarks additionally include monolingual pairs (`en -> en`, `ta -> ta`):** Included inside the 120-case paired-clause verification suite.

---

## Datasets, Provenance & Credits

All datasets included in this public submission are **synthetic benchmarks authored specifically for ArthGuard evaluation**, clearly labelled as synthetic and never attributed to official government publications. Independent human bilingual review of Tamil examples remains marked pending:

- **Paired-Clause Verification Dataset ([evaluation/verification/dataset.json](evaluation/verification/dataset.json)):** `120` synthetic bilingual clause pairs (`30` calibration, `90` held-out; disjoint `document_id` splits; `70` `en->ta`, `19` `ta->en`, `16` `en->en`, `15` `ta->ta`) plus `16` targeted regression pairs ([regression_dataset.json](evaluation/verification/regression_dataset.json)).
- **Document-Level Synthetic Alignment Datasets ([datasets/alignment/](datasets/alignment/README.md)):** Synthetic `calibration.json` (`6` cases across library membership, workshop registration, seed distribution) and `held_out.json` (`6` cases across mobile eye clinic, recycling drive, solar rebate) with 1-based `matches`, `missing_source_clauses`, `extra_target_clauses`, and `fact_changes` (`amount`, `date`, `eligibility`).
- **Contract Fixture ([datasets/fixtures/v2_synthetic_audit.json](datasets/fixtures/v2_synthetic_audit.json)):** Illustrative synthetic scholarship notice from `docs/API_CONTRACT.md`.

---

## Evaluation Methodology, Keyword Baseline Comparison & Measured Results

Standalone paired-clause verification, paired-clause similarity baselines, document-level alignment, and end-to-end document hybrid evaluation measure distinct tasks on separate datasets and are kept strictly separate:

1. **Y2.1 Standalone Deterministic Verification ([standalone_results.json](evaluation/verification/standalone_results.json), `90` held-out paired clauses / `82` non-ambiguous / `8` ambiguous):**
   - `TP = 50, FP = 0, FN = 10` → **Precision `1.000`, Recall `0.8333`, F1 `0.9091`**, equivalent-pair confirmed FP rate `0.000`, ambiguous review recall `1.000` (`8/8`).
   - Post-fix Y2.3 regression ([regression_results.json](evaluation/verification/regression_results.json), `16` fresh cases / `13` non-ambiguous / `3` ambiguous): `TP = 5, FP = 0, FN = 0` → `Precision = 1.000, Recall = 1.000, F1 = 1.000`, ambiguous review recall `1.000` (`3/3`).
2. **Y2.2 Paired-Clause Keyword & Param 2 Baselines ([baseline_results.json](evaluation/verification/baseline_results.json), `n = 82` held-out non-ambiguous pairs, calibration-tuned Param 2 threshold `0.927122`, `240` unique texts / `15` API requests / `4,966` tokens):**
   - `Always-Predict-Discrepancy`: Precision `0.7317`, Recall `1.0000`, F1 `0.8451`, Eq. FP Rate `1.0000`
   - `Lexical Token Jaccard` (`thr = 0.846254`): Precision `0.7317`, Recall `1.0000`, F1 `0.8451`, Eq. FP Rate `1.0000`
   - `Lexical Character 3-gram` (`thr = 0.907792`): Precision `0.7250`, Recall `0.9667`, F1 `0.8286`, Eq. FP Rate `1.0000`
   - `Param 2 Embedding-Only Cutoff` (`thr = 0.927122`): Precision `0.8361`, Recall `0.8500`, F1 `0.8430`, Balanced Accuracy `0.6977`, Eq. FP Rate `0.4545`
   - *Conclusion:* Cross-script lexical overlap fails across English and Tamil, and high embedding cosine proximity does not distinguish equivalent translations from numeric/date/eligibility contradictions, demonstrating the necessity of combining Param 2 semantic alignment with deterministic verification.
3. **Document-Level Synthetic Alignment & End-to-End Hybrid Benchmarks (`6` synthetic held-out public-notice cases / `18` source & `18` target clauses / `16` gold pairs / `3` gold `fact_changes` / `6` Param 2 batches / `377` tokens):**
   - **Document Alignment ([evaluation/alignment/results.json](evaluation/alignment/results.json)):**
     - `Lexical Overlap` (`[0.05, 0.2, 0.03]`): `TP = 0, FP = 0, FN = 16` → Precision `—`, Recall `0.000`, F1 `0.000`, Omission Recall `1.000` (`2/2`)
     - `Param 2 Semantic Alignment` (`[0.65, 0.8, 0.03]`): `TP = 16, FP = 0, FN = 0` → **Precision `1.000`, Recall `1.000`, F1 `1.000`**, Omission Recall `0.500` (`1/2`, 1 missing/extra pair gated as `uncertain`)
   - **End-to-End Hybrid Pipeline ([evaluation/verification/hybrid_held_out_results.json](evaluation/verification/hybrid_held_out_results.json), `3,490.03 ms`):**
     - Alignment P/R/F1 `1.000` (`16/0/0`); Discrepancy Verification `TP = 2, FP = 0, FN = 1` → **Precision `1.000`, Recall `0.6667`, F1 `0.8000`** (`AMOUNT_MISMATCH`: `1/1`, `DATE_MISMATCH`: `1/1`, `ELIGIBILITY_MISMATCH`: `0/1` on `solar-rebate-eligibility`), no-discrepancy false-positive rate `0.000` (`0/4`), exact case finding-set accuracy `0.6667` (`4/6`).

```powershell
.\backend\.venv\Scripts\python.exe -m evaluation.alignment.run --dataset datasets/alignment/held_out.json --output evaluation/alignment/results.json --live
.\backend\.venv\Scripts\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/held_out.json --live --output evaluation/verification/hybrid_held_out_results.json --outputs-file evaluation/verification/hybrid_held_out_outputs.json
```

---

## Honest Limitations

- **One-to-One MVP Alignment:** Merged or split multi-clause sentences may trigger `uncertain` / `REVIEW_REQUIRED` flags rather than forced matches.
- **Deterministic Rule Boundaries:** Rules prioritize zero false alarms over heuristic guessing; unrepresented subtle scope paraphrases (e.g., `"Only owner-occupiers qualify"` vs `"Owner-occupiers and tenants qualify"` without negation markers) can be missed unless human reviewers inspect matched clauses.
- **Synthetic Data Pending Bilingual Review:** All committed evaluation datasets are synthetic and await independent human bilingual validation.
- **Event API Access:** BharatGen API keys are event-scoped; once credentials expire or rate-limit, Live `/api/audit` calls return explicit HTTP `503`/`502` responses while Demo Mode stays available.
- **Windows Temp Space Note:** On Windows machines where `C:` has zero free space, redirect `TEMP`/`TMP` to `D:` for >1 MB PDF multipart uploads.

---

## Deployment Instructions

- **Frontend on Vercel ([frontend/vercel.json](frontend/vercel.json)):**
  - Set Vercel **Root Directory** to `frontend` (`framework: vite`, `npm run build` → `dist/`).
  - Set environment variable `VITE_API_BASE_URL` to your deployed backend URL (never store `BHARATGEN_API_KEY` in Vercel or `VITE_*`).
- **Backend on Render ([render.yaml](render.yaml)):**
  - Deploy from the **repository root** (`pip install -r backend/requirements.txt`, `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`, `PYTHON_VERSION=3.12.5`, `healthCheckPath=/api/health`) so `evaluation/` remains accessible to `GET /api/evaluation`.
  - Configure `BHARATGEN_API_KEY` (secret) and `ARTHGUARD_FRONTEND_ORIGIN` (comma-separated exact `https://` Vercel origins).
