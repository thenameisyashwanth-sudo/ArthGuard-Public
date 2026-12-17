# ArthGuard V2 — Standalone Verification Error Analysis (Y2.1)

**Dataset:** `evaluation/verification/dataset.json` (120 frozen synthetic pairs: 30 calibration, 90 held-out)  
**Metrics file:** `evaluation/verification/standalone_results.json`  
**Case outputs:** `evaluation/verification/outputs.json`  
**Policy note:** The dataset was frozen prior to running evaluation; no verifier rules or expected labels were modified to tune scores.

---

## 1. Summary of Observed Outcomes (120 Cases)

- **Exact finding-set matches:** `103 / 120` (`24 / 30` calibration = `80.0%`; `79 / 90` held-out = `87.8%`)
- **Non-exact outcomes:** `17 / 120` (`6` calibration, `11` held-out)
- **Confirmed discrepancy false positives on equivalent pairs:** `0 / 30` (`0.0%` across both splits)
- **Confirmed discrepancy false positives on ambiguous pairs:** `0 / 10` (`0.0%` across both splits)
- **Ambiguous-case `REVIEW_REQUIRED` detection:** `10 / 10` (`100.0%`)

---

## 2. Failure Breakdown by Error Category

### A. Unsupported Expressions (8 cases)

1. **`cal-amt-05` (`missed_discrepancy`)** — *"fifty thousand rupees"* vs *"ஐயாயிரம் ரூபாய்"*.  
   - **Reason:** Both sides use spelled-out cardinal number words rather than digits; word-to-number parsing is outside V2 deterministic numeric extraction (`PRED: []`).
2. **`hold-amt-14` (`uncertain_fallback_on_discrepancy`)** — *"Rs. 1,800"* vs *"ஆயிரத்து இருநூறு ரூபாய்"*.  
   - **Reason:** Source uses digits (`1800 INR`) while target uses Tamil spelled-out words; verifier finds only one explicit currency amount and safely emits `REVIEW_REQUIRED`.
3. **`cal-num-01` (`uncertain_fallback_on_discrepancy`)** — *"Thirty percent"* vs *"20 சதவீதம்"*.  
   - **Reason:** English spelled-out percentage (`Thirty percent`) is unsupported, leaving only `20%` on the Tamil side and emitting `REVIEW_REQUIRED`.
4. **`hold-num-13` (`uncertain_fallback_on_discrepancy`)** — *"ninety percent"* vs *"85 சதவீதம்"*.  
   - **Reason:** English spelled-out percentage (`ninety percent`) is unsupported, yielding single-sided `85%` → `REVIEW_REQUIRED`.
5. **`cal-dt-05` (`uncertain_fallback_on_discrepancy`)** — *"10.09.2027"* vs *"செப்டம்பர் 20, 2027"*.  
   - **Reason:** Dot-separated dates (`DD.MM.YYYY`) are not parsed by `dates.py`; target yields `2027-09-20` alone → `REVIEW_REQUIRED`.
6. **`hold-dt-13` (`missed_discrepancy`)** — *"14.02.2027"* vs *"21.02.2027"*.  
   - **Reason:** Neither dot-separated numeric date is extracted by `dates.py`, and `numbers.py` does not match multi-dot strings (`PRED: []`).
7. **`hold-dt-14` (`uncertain_fallback_on_discrepancy`)** — *"end of November 2027"* vs *"நவம்பர் 15, 2027"*.  
   - **Reason:** Relative phrase *"end of"* is not resolved to day 30; `dates.py` extracts `November 2027` (`ym` granularity) vs `2027-11-15` (`ymd`), triggering appropriate granularity uncertainty (`REVIEW_REQUIRED`).
8. **`cal-elig-05`, `hold-elig-08`, `hold-elig-13`, `hold-elig-14`, `hold-elig-15` (`missed_discrepancy`, 5 cases)** — Paraphrased / scope-based / implicit eligibility differences:
   - `cal-elig-05`: *"Only uninsured households..."* vs *"காப்பீடு உள்ள குடும்பங்களும்..."* (implicit exclusion via `"Only"` without explicit negative predicate).
   - `hold-elig-08`: *"excluded from the research fellowship"* (`_EN_NEG_ELIG_RE` expected `excluded from (?:the )?(?:scheme|scholarship|benefit|program|programme)` and missed `"research fellowship"`).
   - `hold-elig-13`: *"must not hold any other central government fellowship"* vs *"இதையும் சேர்த்துப் பெறலாம்"* (concurrent holding prohibition paraphrase).
   - `hold-elig-14`: *"Only permanent residents of the district may apply"* vs *"பிற மாவட்டங்களில் வசிப்பவர்களும்... விண்ணப்பிக்கலாம்"* (restrictive `"Only ..."` scope difference).
   - `hold-elig-15`: *"அவசர ஊர்தி நுழைவுக்கு எந்தக் கட்டணமும் கிடையாது"* vs *"barred from entering without a toll pass"* (free-entry vs conditional bar without explicit matching positive eligibility keyword in Tamil).

### B. Incorrect Normalization / Regex Boundary Bugs (4 cases — Discovered by Benchmark)

1. **`cal-num-02` (`uncertain_fallback_on_discrepancy`)** — *"மொத்த காலிப் பணியிடங்களின் எண்ணிக்கை 450 ஆகும்."* vs *"The total number of vacancies notified is 350."*  
   - **Root cause:** In `numbers.py`, `_BARE_NUM_RE` uses trailing lookahead `(?![0-9.])`, which rejects a sentence-ending number immediately followed by a period (`350.`), extracting `450` on the Tamil side and `None` on the English side → `REVIEW_REQUIRED`.
2. **`hold-num-08` (`uncertain_fallback_on_discrepancy`)** — *"குழந்தைகளுக்கான மருந்து அளவு 250 மில்லி ஆகும்."* vs *"Paediatric liquid dosage is 500 ml."*  
   - **Root cause:** In `numbers.py`, `_AGE_BEFORE_RE` lacks a leading word boundary `\b` before `age`, so `"dosage"` matched `"age"` and extracted `"500 years (age)"` instead of `"500 ml"` (`volume`), causing an incompatible-unit `REVIEW_REQUIRED` (`volume vs age`).
3. **`hold-num-02` (`uncertain_fallback_on_discrepancy`)** — *"அதிகபட்ச வயது வரம்பு 32 வயது ஆகும்."* vs *"The upper age limit for applicants is 28 years."*  
   - **Root cause:** `"for applicants"` sits between `"age limit"` and `"is 28 years"`, so `_AGE_BEFORE_RE` did not capture `28` as `age`; `_UNIT_NUM_RE` extracted `"28 years"` (`duration_y`) while Tamil extracted `"32 years (age)"` (`age`), triggering incompatible-context `REVIEW_REQUIRED` (`age vs duration_y`).
4. **`hold-eq-09` (`review_overflag_on_equivalent`)** — *"Age limit for general candidates is between 18 and 30 years."* vs *"பொதுப் பிரிவு விண்ணப்பதாரர்களுக்கான வயது வரம்பு 18 முதல் 30 வயது வரை."*  
   - **Root cause:** Same intervening prepositional phrase (`"for general candidates"`) prevented `_AGE_RANGE_RE` from binding `"Age limit"` to `"18 and 30 years"`, so English extracted `(18 count, 30 duration_y)` while Tamil extracted `(18 age, 30 age)` → `REVIEW_REQUIRED` false alarm on an equivalent pair.

### C. Incorrect Context Comparison (1 case)

1. **`cal-eq-08` (`review_overflag_on_equivalent`)** — *"open from 9 AM to 8 PM"* vs *"காலை 9 மணி முதல் இரவு 8 மணி வரை"*.  
   - **Root cause:** In Tamil clock-time phrasing, `"9 மணி"` means `"9 o'clock"` rather than `"9 hours"` duration, whereas `numbers.py` maps all `மணி` occurrences to `duration_hd` (`hours`), and English `9 AM` / `8 PM` are parsed as `count` (`9; 8`), causing `REVIEW_REQUIRED` on an equivalent time-of-day clause.

### D. Confirmed Discrepancy False Positives (0 cases)

- Zero false positives (`AMOUNT_MISMATCH`, `DATE_MISMATCH`, `NUMBER_MISMATCH`, `ELIGIBILITY_MISMATCH`) occurred on any of the 30 equivalent pairs or 10 ambiguous pairs.

### E. Appropriate Uncertainty vs Missed Discrepancy Summary

- Of the 17 non-exact cases:
  - **8** were conservative `REVIEW_REQUIRED` fallbacks on genuine discrepancies where one side used an unsupported or unaligned form (`cal-dt-05`, `cal-num-01`, `cal-num-02`, `hold-amt-14`, `hold-dt-14`, `hold-num-02`, `hold-num-08`, `hold-num-13`), so they still surfaced to a human reviewer rather than silently passing.
  - **7** were complete misses (`PRED: []`) on spelled-out currency (`cal-amt-05`), dot-separated dates (`hold-dt-13`), and paraphrased/restrictive eligibility clauses (`cal-elig-05`, `hold-elig-08`, `hold-elig-13`, `hold-elig-14`, `hold-elig-15`).
  - **2** were `REVIEW_REQUIRED` over-flags on equivalent pairs (`cal-eq-08`, `hold-eq-09`).

---

## 3. Recommended Post-Evaluation Fixes (For Next Engineering Cycle, Not Applied Before Freezing)

1. Add word boundary `\b` to `_AGE_BEFORE_RE` (`\bage\b`) in `numbers.py` so `"dosage"`/`"stage"`/`"page"` never match `age`.
2. Fix `_BARE_NUM_RE` trailing lookahead from `(?![0-9.])` to `(?!(?:\.\d|\d))` so sentence-final integers like `"350."` are extracted.
3. Allow sentence-level `"age"`/`"வயது"` context propagation onto `"years"` mentions and support `DD.MM.YYYY` dot dates cleanly.
4. Distinguish Tamil clock-time (`காலை/மாலை/இரவு <N> மணி`) from duration (`<N> மணி நேரம்`), and generalize English `"excluded from ..."` and `"Only <group> ..."` eligibility rules.
