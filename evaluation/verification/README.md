# ArthGuard V2 — Verification Evaluation (ArthLab)

This directory contains the reproducible offline evaluation dataset, runner, standalone deterministic metrics, error analysis, and pending end-to-end comparison contract for `backend/app/verification/`.

## Artifacts in This Directory

| File | Purpose |
|---|---|
| `dataset.json` | Frozen 120-case synthetic bilingual dataset (`30` calibration, `90` held-out; disjoint `document_id` splits). |
| `evaluate.py` | Reproducible CLI runner supporting `--mode standalone` (Y2.1 deterministic metrics + case outputs) and `--mode hybrid` (end-to-end Param 2 vs lexical vs hybrid comparison). |
| `standalone_results.json` | Measured Y2.1 standalone deterministic verifier metrics (`verify_pair` + `classify_rights`) across calibration and held-out splits. |
| `outputs.json` | Per-case actual verifier outputs and outcome tags for all 120 cases. |
| `error_analysis.md` | Detailed root-cause error analysis across all 17 non-exact cases. |
| `results.json` | Contract artifact for end-to-end Param 2 hybrid evaluation; remains explicitly `status: "pending"` until Hariprasad supplies Param 2 cosine scores and lexical baseline scores. |
| `sample_schema.json` | Minimal record template showing the frozen schema including `embedding_similarity` and `lexical_similarity` fields. |
| `baseline_evaluate.py` | Y2.2 paired-clause baseline runner comparing lexical (token Jaccard, char 3-gram), BharatGen Param 2 (`param2-embedding`), and deterministic `verify_pair` on the frozen 120-case dataset. |
| `baseline_results.json` | Measured Y2.2 baseline comparison metrics, subgroup breakdowns, and similarity distributions. |
| `baseline_scores.json` | Per-case lexical and Param 2 cosine similarity scores across all 120 pairs. |
| `baseline_outputs.json` | Per-case baseline binary predictions and deterministic verifier findings. |
| `baseline_analysis.md` | Analysis of lexical and Param 2 baselines vs deterministic verification. |
| `hybrid_evaluate.py` | End-to-end document-level hybrid evaluation runner exercising `build_audit()`, `Param2Client`, `assign_matches()`, `verify_pair()`, and `classify_rights()`, separating alignment failures from deterministic verification failures. |
| `test_hybrid_evaluate.py` | Offline unit tests for `hybrid_evaluate.py` using mocked embeddings and CLI dry-run checks. |

## Metric Definitions

- **Binary Discrepancy P/R/F1 (`AMOUNT_MISMATCH`, `DATE_MISMATCH`, `NUMBER_MISMATCH`, `ELIGIBILITY_MISMATCH`):** Evaluated on non-ambiguous pairs; `REVIEW_REQUIRED` is tracked separately rather than counted as a confirmed discrepancy.
- **Exact Finding-Set Accuracy:** Fraction of cases where `set(predicted_finding_types) == set(expected_finding_types)`.
- **Equivalent-Pair False-Positive Rate:** Separated into confirmed discrepancy FP rate and `REVIEW_REQUIRED` over-flagging rate.
- **Ambiguous-Case Review Detection Rate:** Fraction of `is_ambiguous: true` cases that emit `REVIEW_REQUIRED`.

## Dataset & Provenance Caveats

- All 120 cases are **synthetic** (`"synthetic": true`), inspired by Indian public schemes (scholarships, admissions, welfare, recruitment, healthcare, public safety), Wikipedia, and general notices. None are attributed to official government publications.
- Tamil examples carry `"bilingual_review_status": "pending_manual_tamil_review"` until independent human bilingual review occurs.
- **Semantic similarity vs. factual consistency:** High embedding cosine similarity (`param2-embedding`) measures semantic topic proximity, **not** factual or numerical equivalence. Standalone deterministic evaluation (`standalone_results.json`) and paired-clause baseline comparisons (`baseline_results.json`) must **not** be presented as full-document alignment quality or end-to-end hybrid performance (`results.json` remains `pending`).

## Reproduction Commands

From repository root (`D:\BharatGen\ArthGuard`):

```powershell
# 1. Run standalone Y2.1 verification evaluation on the frozen 120-case dataset
.\.venv\Scripts\python.exe evaluation/verification/evaluate.py --mode standalone --input evaluation/verification/dataset.json --output evaluation/verification/standalone_results.json --outputs-file evaluation/verification/outputs.json

# 2. Verify pending hybrid results.json contract remains intact
.\.venv\Scripts\python.exe evaluation/verification/evaluate.py --output evaluation/verification/results.json

# 3. Run Y2.2 paired-clause lexical + Param 2 embedding baselines (set BHARATGEN_API_KEY in PowerShell first for Param 2)
# $env:BHARATGEN_API_KEY = "<your-key>"
.\.venv\Scripts\python.exe evaluation/verification/baseline_evaluate.py

# 3b. Recompute metrics offline from saved baseline_scores.json without making API calls
.\.venv\Scripts\python.exe evaluation/verification/baseline_evaluate.py --from-scores-file evaluation/verification/baseline_scores.json

# 4. Once Hariprasad provides measured end-to-end hybrid alignment + scores:
.\.venv\Scripts\python.exe evaluation/verification/evaluate.py --mode hybrid --input path/to/scored_dataset.json --output evaluation/verification/results.json

# 5. Run the end-to-end document-level hybrid pipeline runner (offline validation only):
.\backend\.venv\Scripts\python.exe -m pytest -v evaluation/verification/test_hybrid_evaluate.py
.\backend\.venv\Scripts\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/held_out.json

# 6. Run live end-to-end hybrid evaluation against Param 2 (when BHARATGEN_API_KEY is configured):
# .\backend\.venv\Scripts\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/calibration.json --live --output backend/.pytest_cache/hybrid_calibration_results.json
# .\backend\.venv\Scripts\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/held_out.json --live --output evaluation/verification/hybrid_held_out_results.json --outputs-file evaluation/verification/hybrid_held_out_outputs.json
```
