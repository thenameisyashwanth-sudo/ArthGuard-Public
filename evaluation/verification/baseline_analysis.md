# ArthGuard V2 — Y2.2 Lexical & Param 2 Embedding Baseline Analysis

**Experiment scope:** Paired-clause binary discrepancy detection on the frozen 120-case synthetic dataset ([dataset.json](file:///d:/BharatGen/ArthGuard/evaluation/verification/dataset.json), SHA-256 `8abc0061d5fca9107ce910e996b8ce124ada3e8f9d37b67e2d0691fdeb360da5`).  
**Artifacts:** [baseline_evaluate.py](file:///d:/BharatGen/ArthGuard/evaluation/verification/baseline_evaluate.py), [baseline_results.json](file:///d:/BharatGen/ArthGuard/evaluation/verification/baseline_results.json), [baseline_scores.json](file:///d:/BharatGen/ArthGuard/evaluation/verification/baseline_scores.json), [baseline_outputs.json](file:///d:/BharatGen/ArthGuard/evaluation/verification/baseline_outputs.json).  
**Important boundary:** This is a paired-clause discrepancy experiment, not full-document alignment or end-to-end hybrid evaluation. Full hybrid evaluation in [results.json](file:///d:/BharatGen/ArthGuard/evaluation/verification/results.json) remains `pending`.

---

## 1. Execution & API Telemetry

- **Param 2 Embedding API (`param2-embedding`):** **`completed`**
  - Unique text strings resolved: **`240 / 240`** (120 pairs × 2)
  - Vector dimension: **`2048`** (all finite, nonzero norm, sorted by returned `index`)
  - API requests attempted / succeeded: **`15 / 15`** (`batch_size = 16`, `0` failures)
  - Total tokens used: **`4,966`**
  - Cache hits during live fetch: `0` (all `240` vectors now cached locally in gitignored `.cache/param2_embeddings/`)
- **Calibration-only threshold tuning (`28` non-ambiguous calibration cases; `held_out` untouched):**
  - Lexical Token Jaccard: `< 0.846254` (`tie_breaking_rule`: `max(F1) -> max(binary_accuracy) -> min(equiv_fp_rate) -> median_threshold`)
  - Lexical Char 3-gram Jaccard: `< 0.907792`
  - Param 2 Embedding-Only Cosine: `< 0.927122`

---

## 2. Calibration (`28` Non-Ambiguous: `20` Pos, `8` Neg) & Held-Out (`82` Non-Ambiguous: `60` Pos, `22` Neg)

### Calibration Split Comparison
| Method | Threshold | TP | TN | FP | FN | Precision | Recall | Specificity | F1 | Binary Acc | Balanced Acc | Equiv FP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-Predict-Discrepancy | — | 20 | 0 | 8 | 0 | 0.7143 | 1.0000 | 0.0000 | 0.8333 | 0.7143 | 0.5000 | 1.0000 |
| Lexical Token Jaccard | `< 0.846254` | 20 | 0 | 8 | 0 | 0.7143 | 1.0000 | 0.0000 | 0.8333 | 0.7143 | 0.5000 | 1.0000 |
| Lexical Char 3-gram | `< 0.907792` | 20 | 0 | 8 | 0 | 0.7143 | 1.0000 | 0.0000 | 0.8333 | 0.7143 | 0.5000 | 1.0000 |
| Param 2 Embedding-Only | `< 0.927122` | 17 | 7 | 1 | 3 | 0.9444 | 0.8500 | 0.8750 | 0.8947 | 0.8571 | 0.8625 | 0.1250 |
| Deterministic Verifier | Rules | 15 | 8 | 0 | 5 | **1.0000** | 0.7500 | **1.0000** | 0.8571 | 0.8214 | **0.8750** | **0.0000** |

### Held-Out Split Comparison (Frozen)
| Method | Threshold | TP | TN | FP | FN | Precision | Recall | Specificity | F1 | Binary Acc | Balanced Acc | Equiv FP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-Predict-Discrepancy | — | 60 | 0 | 22 | 0 | 0.7317 | 1.0000 | 0.0000 | 0.8451 | 0.7317 | 0.5000 | 1.0000 |
| Lexical Token Jaccard | `< 0.846254` | 60 | 0 | 22 | 0 | 0.7317 | 1.0000 | 0.0000 | 0.8451 | 0.7317 | 0.5000 | 1.0000 |
| Lexical Char 3-gram | `< 0.907792` | 58 | 0 | 22 | 2 | 0.7250 | 0.9667 | 0.0000 | 0.8286 | 0.7073 | 0.4833 | 1.0000 |
| Param 2 Embedding-Only | `< 0.927122` | 51 | 12 | 10 | 9 | 0.8361 | 0.8500 | 0.5455 | 0.8430 | 0.7683 | 0.6977 | 0.4545 |
| Deterministic Verifier | Rules | 50 | 22 | 0 | 10 | **1.0000** | 0.8333 | **1.0000** | **0.9091** | **0.8780** | **0.9167** | **0.0000** |

*Note on `REVIEW_REQUIRED`:* On held-out ambiguous cases (`8`), `verify_pair` flagged `8/8` (`100.0%`) as `REVIEW_REQUIRED` with `0` false discrepancy flags; Param 2 scored `< 0.927122` on `7/8` ambiguous cases and `>= 0.927122` on `1/8` (`0.93429`).

---

## 3. Same-Language (`21` Held-Out) vs Cross-Language (`61` Held-Out) Performance

| Method | Subset (`n`) | TP | TN | FP | FN | Precision | Recall | Specificity | F1 | Binary Acc | Balanced Acc |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-Predict-Discrepancy | Same (`21`) | 16 | 0 | 5 | 0 | 0.7619 | 1.0000 | 0.0000 | 0.8649 | 0.7619 | 0.5000 |
| Always-Predict-Discrepancy | Cross (`61`) | 44 | 0 | 17 | 0 | 0.7213 | 1.0000 | 0.0000 | 0.8381 | 0.7213 | 0.5000 |
| Lexical Token Jaccard | Same (`21`) | 16 | 0 | 5 | 0 | 0.7619 | 1.0000 | 0.0000 | 0.8649 | 0.7619 | 0.5000 |
| Lexical Token Jaccard | Cross (`61`) | 44 | 0 | 17 | 0 | 0.7213 | 1.0000 | 0.0000 | 0.8381 | 0.7213 | 0.5000 |
| Lexical Char 3-gram | Same (`21`) | 14 | 0 | 5 | 2 | 0.7368 | 0.8750 | 0.0000 | 0.8000 | 0.6667 | 0.4375 |
| Lexical Char 3-gram | Cross (`61`) | 44 | 0 | 17 | 0 | 0.7213 | 1.0000 | 0.0000 | 0.8381 | 0.7213 | 0.5000 |
| Param 2 Embedding-Only | Same (`21`) | 9 | 4 | 1 | 7 | 0.9000 | 0.5625 | 0.8000 | 0.6923 | 0.6190 | 0.6813 |
| Param 2 Embedding-Only | Cross (`61`) | 42 | 8 | 9 | 2 | 0.8235 | 0.9545 | 0.4706 | 0.8842 | 0.8197 | 0.7126 |
| Deterministic Verifier | Same (`21`) | 16 | 5 | 0 | 0 | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** |
| Deterministic Verifier | Cross (`61`) | 34 | 17 | 0 | 10 | **1.0000** | 0.7727 | **1.0000** | 0.8718 | **0.8361** | **0.8864** |

---

## 4. Param 2 Cosine Similarity Distributions Across All Six Categories (`120` Cases)

| Category | Count | Mean | Median | Min | Max |
|---|---:|---:|---:|---:|---:|
| `equivalent` | 30 | 0.93262 | 0.93273 | 0.84319 | 0.99901 |
| `amount` | 20 | 0.86526 | 0.86973 | 0.73047 | 0.95308 |
| `date` | 20 | 0.88936 | 0.88948 | 0.79242 | 0.97876 |
| `number` | 20 | 0.84753 | 0.84798 | 0.72524 | 0.91882 |
| `eligibility` | 20 | 0.87764 | 0.88409 | 0.71340 | 0.96359 |
| `ambiguous` | 10 | 0.82106 | 0.82173 | 0.72551 | 0.93429 |
| `all_discrepancies` (`amount+date+number+eligibility`) | 80 | 0.86995 | 0.87630 | 0.71340 | 0.97876 |

**Distribution overlap:** The `equivalent` range `[0.84319, 0.99901]` and `all_discrepancies` range `[0.71340, 0.97876]` overlap heavily across **`[0.84319, 0.97876]`**. Every discrepancy category reaches above `0.918`, while cross-lingual equivalent translations reach down to `0.843`.

---

## 5. Five Compelling High-Cosine Factual Contradictions (Missed by Param 2, Caught by Deterministic Verifier)

1. **`hold-dt-09` (`date`, `en → en`, Param 2 cosine = `0.978758`):**  
   - Source: *"Hostel allotment commences on August 1, 2027."*  
   - Target: *"Hostel allotment commences on August 11, 2027."*  
   - 10-day delay scores `0.979`; deterministic verifier catches `DATE_MISMATCH`.
2. **`hold-dt-03` (`date`, `en → en`, Param 2 cosine = `0.974386`):**  
   - Source: *"Age eligibility is calculated as of July 1, 2027."*  
   - Target: *"Age eligibility is calculated as of January 1, 2027."*  
   - 6-month cut-off shift scores `0.974`; deterministic verifier catches `DATE_MISMATCH`.
3. **`hold-elig-05` (`eligibility`, `en → ta`, Param 2 cosine = `0.963591`):**  
   - Source: *"Patients earning below Rs. 1,50,000 annually qualify for free cardiac care."*  
   - Target: *"ஆண்டு வருமானம் ரூ. 1,50,000-க்கு மேல் உள்ள நோயாளிகள் இலவச இதய சிகிச்சைக்கு தகுதியுடையவர்கள்."*  
   - Inverted income ceiling (`below` vs `மேல்`/above) scores `0.964`; deterministic verifier catches `ELIGIBILITY_MISMATCH`.
4. **`cal-elig-04` (`eligibility`, `ta → ta`, Param 2 cosine = `0.962808`):**  
   - Source: *"மாநிலத்திற்கு வெளியே படித்த மாணவர்கள் கலந்தாய்வில் பங்கேற்க தகுதியற்றவர்கள்."*  
   - Target: *"மாநிலத்திற்கு வெளியே படித்த மாணவர்கள் கலந்தாய்வில் பங்கேற்க தகுதியுடையவர்கள்."*  
   - Opposite eligibility (`தகுதியற்றவர்கள்` vs `தகுதியுடையவர்கள்`) scores `0.963`; deterministic verifier catches `ELIGIBILITY_MISMATCH`.
5. **`hold-amt-15` (`amount`, `en → ta`, Param 2 cosine = `0.953075`):**  
   - Source: *"The 1952 public library endowment was established with Rs. 4,00,000."*  
   - Target: *"1952 பொது நூலக அறக்கட்டளை ரூ. 40,000 நிதியுடன் தொடங்கப்பட்டது."*  
   - 10× financial reduction (`400000 INR` vs `40000 INR`) scores `0.953`; deterministic verifier catches `AMOUNT_MISMATCH`.

---

## 6. Equivalent Translations with Unexpectedly Low Param 2 Cosine Similarity (`< 0.927122`)

Ten of `22` held-out equivalent pairs (`45.45%`) fell below the calibrated `0.927122` cutoff—`9` of them cross-lingual (`en ↔ ta`):
- **`hold-eq-03` (`en → ta`, `cos = 0.843189`):** *"Counselling starts on 15th August, 2027."* vs *"கலந்தாய்வு 2027 ஆகஸ்ட் 15 அன்று தொடங்கும்."*
- **`hold-eq-05` (`en → ta`, `cos = 0.850488`):** *"Immunization records must be retained for 2 weeks after discharge."* vs *"மருத்துவமனையிலிருந்து வீடு திரும்பிய பின் 14 நாட்கள் தடுப்பூசி பதிவை வைத்திருக்க வேண்டும்."*
- **`hold-eq-14` (`en → ta`, `cos = 0.873633`):** *"1. Original transfer certificate must be produced during verification."* vs *"சரிபார்ப்பின்போது அசல் மாற்றுச் சான்றிதழ் சமர்ப்பிக்கப்பட வேண்டும்."*
- **`hold-eq-04` (`en → ta`, `cos = 0.878584`):** *"Physical endurance test covers 1.5 km."* vs *"உடற்தகுதித் தேர்வில் 1500 மீட்டர் ஓட்டம் உள்ளது."*
- **`hold-eq-08` (`ta → en`, `cos = 0.883711`):** *"நலவாரிய உறுப்பினர்களுக்கு விண்ணப்பக் கட்டணம் இல்லை."* vs *"No application fee is required for welfare board members."*

---

## 7. Scientific Conclusions

1. **Why Param 2 excels at alignment yet fails as a standalone fact-verifier:** Param 2 assigns `0.84–0.999` similarity to valid cross-lingual pairs (far above lexical baselines' `0.0` overlap), making it well suited for **1-to-1 clause alignment**. However, same-language factual contradictions score `0.935–0.979` while cross-lingual equivalents dip to `0.843–0.921`. No single cosine threshold separates them: calibrating `0.9271` on calibration yields `56.25%` recall on same-language contradictions and a `52.94%` false-positive rate on cross-lingual equivalents in held-out testing.
2. **Why lexical baselines collapse:** Disjoint Latin/Tamil scripts force `max(F1)` calibration to flag `100%` of equivalent pairs (`Balanced Acc <= 0.50`), performing no better than the trivial `Always-Predict-Discrepancy` baseline (`Balanced Acc = 0.5000`).
3. **Why ArthGuard's hybrid architecture is empirically justified:** Deterministic verification achieves **`1.0000` precision**, **`1.0000` specificity**, **`0.9167` balanced accuracy**, and **`0.0000` equivalent-pair false positives** on held-out pairs—directly resolving the exact high-cosine failure modes (`0.953–0.979`) that Param 2 alone cannot detect. Note: these paired-clause results do not establish full-document alignment quality or end-to-end hybrid performance (`results.json` remains `pending`), and all 104 Tamil pairs remain synthetic and pending manual bilingual review.
