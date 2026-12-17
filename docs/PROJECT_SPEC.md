# ArthGuard V2 — Project specification
**Frozen MVP scope • BharatGen Embeddathon 2026 • 16–17 December • Hariprasad and Yashwanth**

This supersedes the original proposal and handbook. Implementation has not started. Read this with API_CONTRACT.md and TEAM_RESPONSIBILITIES.md. Commit all three to the existing develop branch before work.

## 1. Product and problem
**Tagline:** Your language should not determine what information, knowledge or access to rights you receive.

Public notices in different Indian languages may omit eligibility, benefits, deadlines or obligations, even when the overall meaning seems similar. Independently authored Wikipedia articles can expose uneven access to knowledge about the same topic. Existing semantic search identifies related content but does not establish factual equivalence.

ArthGuard is a human-review assistant that aligns two related documents, flags possible omissions and conflicting structured facts, quantifies directional semantic coverage, and supports evidence-based evaluation. The initial users are students, public communication and translation reviewers, NGOs and Wikipedia editors. Government notice auditing is the primary social-impact use case; Wikipedia is a distinct secondary use case. English is the initial reference, Tamil the target, with reverse direction supported if tested. Do not presume English is always correct or complete.

## 2. Scope and acceptance priorities
| Capability | P0 required deliverable | P1 only after core works |
|---|---|---|
| ArthAudit | Pasted text/selectable-text PDF; English/Tamil alignment, unmatched and uncertain clauses, dates/amounts/numbers; evidence cards and report | More robust polarity, split/merged clause alignment, persistent reviewer notes |
| ArthEquity | Bidirectional matched-clause coverage, reference-side section breakdown when headings available; Wikipedia mode with distinct labels | Compare more languages, optional weighted indicators |
| ArthRights | Conservative potential impact labels for government notices (benefit, deadline/opportunity, eligibility, obligation/safety); evidence only | Broader validated bilingual vocabulary |
| ArthLab | Reproducible labelled benchmark, simple lexical baseline, embedding-only baseline vs hybrid, measured metrics and small results panel or report | Interactive deterministic mutation generator, richer charts |
| Version Watch | Not required | Manually supplied version metadata only |
| SamajCheck | Deferred | Future teach-back concept screening, not consent certification |

P0 does not require four applications, accounts, database, automated crawling, live Wikipedia integration, persistent history, AI OCR, all 22 languages or deployment. A single audit workspace with sections/tabs suffices. Do not add new runtime models. Prioritise audit, coverage, reproducible evaluation, then basic rights labels. If time is tight, clearly disclose missing functionality instead of pretending it works.

## 3. Use modes and user journey
- **Government:** The user confirms related versions of the same notice. Label unmatched source clauses "Potential missing clause" and unmatched target clauses "Additional information". Date, amount and eligibility differences require human review.
- **Wikipedia:** The user selects same-topic articles, pastes bounded extracts or uploads text-bearing PDF, records article URLs, revision/date and headings. Independently authored editions are not necessarily translations. Use "Knowledge coverage gap", "Additional knowledge", and "Potential factual difference"; never automatically call gaps errors, bias, misinformation or proof of factual truth. Sections need not have the same headings.
- **General:** Use neutral labels (unmatched reference/target, potential factual differences).
- Select mode and language, paste/upload both documents, preview extracted text, analyse, inspect original clauses/scores and extracted values, filter findings, review/dismiss locally if time allows, print/export an evidence report. Show source metadata and warnings. Demo fixtures must be explicitly labelled; live failures must not silently switch to mock mode.

## 4. Architecture and stack
React + Vite + TypeScript + Tailwind + shadcn/ui (optional) + Recharts (optional); FastAPI + HTTPX, PyMuPDF, NumPy, SciPy, standard-library regex and Unicode; pytest and optional scikit-learn **metrics only**. Node supported LTS and Python 3.11+. Local-first, stateless audit API; SQLite and accounts are deferred. No new infrastructure.

1. Ingestion: extract selectable text via PyMuPDF, retain original text and optional manual heading metadata; reject unreadable PDFs; offer paste fallback. Segment paragraphs/bullets/sentences without breaking decimals, dates or negation. Preserve IDs and order; normalise only for processing, not display.
2. Param 2: batch text strings to the only model, POST /v1/embeddings using model param2-embedding. Sort response by index; validate count, dimension 2048 (observed), finite nonzero vectors. L2-normalise. Bound retries/timeouts and cache in-memory by model+exact text hash; never cache secrets or log full content by default.
3. Alignment: score matrix S = A @ B.T (normalised vectors). Use candidate gates and Hungarian assignment with explicit dummy unmatched options; maximise allowed total similarity instead of forcing all pairs. Configurable candidate/match thresholds and margin (near-ties -> uncertain). Initial engineering defaults (not benchmark-derived): candidate threshold 0.65, confident-match threshold 0.80, ambiguity margin 0.03. Maximize sum of (similarity minus candidate threshold), with zero-score dummy assignments and forbidden below-threshold edges. Mark a paired row uncertain if below confident threshold or an alternative candidate on either side is within the margin or better. Calibrate on labelled examples; do not claim fixed thresholds work generally. One-to-one matching is MVP; split/merged clauses can cause low coverage, so flag for review instead of certifying an omission.
4. Verification: verify_pair compares canonical numeric/date/currency values only when comparable, uses conservative English/Tamil eligibility cues, and returns evidence and REVIEW_REQUIRED in ambiguous cases. Never equate similarity to fact agreement. A high-confidence alignment can still have a severe discrepancy.
5. Coverage & findings: derive directional metrics from alignment alone; tag rights impact deterministically for government mode, including missing clauses. Keep semantic coverage separate from discrepancy count and uncertainty.
6. FastAPI response: clauses, similarity matrix, alignments, findings, coverage, optional source metadata and warnings. React renders modes, evidence, metrics, report; no AI in browser. ArthLab uses this same pipeline, not another model.

## 5. Language Equity Index (operational definition)
For nonempty source and target, M = number of one-to-one **matched** rows (not uncertain). S = source clause count, T = target clause count.
- Reference coverage = 100 × M/S; target coverage = 100 × M/T. Display one decimal, numerator and denominator. Uncertain rows count in denominators, not numerators. If a denominator is zero, metric is null (request normally rejected).
- The headline "Language Equity Index" is reference coverage in this MVP. It is a directional estimate of aligned content, not translation accuracy, human comprehension, equality of languages or factual correctness. Reference-to-target and target-to-reference may differ. Facts that conflict still count as aligned.
- Source section coverage = matched source clauses in section / total source clauses in that section × 100. Section names are source-side manual headings, not AI-generated topics. If no headings, omit section breakdown; never invent labels. Show uncertain and unmatched counts. Target-only content is separately shown.
- Example (illustrative): 3 matches, 1 missing source clause, 1 extra target clause: S=4, T=4, both coverage=75%. If one match has a date mismatch, coverage still 75%, and one separate fact flag appears.

## 6. ArthRights and verification
For government mode only, apply a small reviewed English/Tamil phrase dictionary to original evidence. Candidate categories: BENEFIT (fee waiver, stipend, refund), OPPORTUNITY (deadline/application), ELIGIBILITY (conditions/exclusion), OBLIGATION_SAFETY (required actions/cautions). Use null if evidence is insufficient. Impact label means potential consequence, not legal determination; do not predict money actually lost or certify eligibility. For a missing source clause, inspect the source text. For a matched discrepancy, inspect both texts. For Wikipedia/general, rights_impact must be null. Stable finding types and severity in API_CONTRACT.md.

Amounts: normalize Unicode digits and comma grouping incl. Indian format, currency markers (INR/Rs/rupee and reviewed Tamil forms), explicit lakh/crore only if unambiguous. Dates: canonicalize explicit day/month/year where available, compare like granularity, mark ambiguous dates. Numbers: compare common explicit units, exclude recognized dates/amounts. Multiple candidate values or unknown unit/context -> REVIEW_REQUIRED. Negation: narrow patterns for comparable eligibility clauses, use human review for ambiguity. No automatic unsupported factual truth verification.

## 7. Data and evaluation (ArthLab)
Target 2–3 real parallel notice pairs (PIB/public institutions) and 2 same-topic English/Tamil Wikipedia article extracts. This is a collection target, not confirmed availability. Log original URLs, date, language, title, revision where available, source licence/attribution and extract boundaries. Respect reuse terms and credit contributors/links; Wikipedia is not an authoritative truth source. Use approved public non-sensitive content. If no parallel notice by 10:30 AM, use clearly labelled handcrafted bilingual demo documents; never impersonate official content.

Minimum target: 20–40 manually labelled clause/issue cases across multiple documents, plus a small calibration split, with more cases only if time allows. Separate calibration and held-out evaluation by original document/topic (including all mutated variants); avoid leakage. Label matching IDs, unmatched direction, discrepancy type and ambiguous/non-comparable cases. Generate controlled variants using deterministic edits: changed amount, day/date, swapped eligibility, removed clause, added clause, reorder and unchanged equivalent formatting. Human-check expected labels; source/target examples remain separate from ground truth.

Compare (a) lexical/token overlap alignment, (b) same Param 2 alignment with embedding-only cutoff for equivalence/discrepancy, (c) hybrid same alignment + rules. For the fact-discrepancy baseline use a threshold tuned on calibration; unmatched source candidates are counted for both. Define TP/FP/FN at case/type or binary discrepancy level consistently; report matching precision/recall/F1, discrepancy precision/recall/F1, omission recall, false flags on unchanged examples, per-type counts, sample size, latency and usage. Treat ambiguous cases separately; specify denominator. Do not claim improvement until measured. Save JSON results and commands. If insufficient cases, present transparent case study instead of fake aggregate scores. The interactive stress generator is optional; offline script plus measured JSON meets lab MVP.

## 8. Preliminary measured API evidence
API gateway: https://api-3cf4b59f.bharatgen.com/v1/embeddings; POST, Bearer token, JSON model param2-embedding and input string or array. From supplied response files: 5 vectors × 2048, 44 tokens, reported cost 0.0044; 11 × 2048, 153 tokens, reported cost 0.0153. All vectors approximately unit norm. FAQ rate 0.10 credits/1000 tokens; rate limits and max input length not verified.

| Comparison | Actual cosine similarity |
|---|---:|
| Education right EN–Hindi | 0.98342 |
| EN–Malayalam | 0.97263 |
| EN–Tamil | 0.96006 |
| EN vs unrelated weather | 0.49190 |
| Jan 31 EN–Tamil equivalent | 0.90446 |
| Jan 15 EN–Tamil equivalent | 0.89628 |
| Eligible EN–Tamil equivalent | 0.92266 |
| Not eligible EN–Tamil equivalent | 0.91234 |
| INR 50,000 vs INR 5,000 | 0.99792 |
| Opposite Tamil eligibility | 0.94664 |
| Jan 31 vs Jan 15 English | 0.93023 |
| Jan 31 vs Jan 15 Tamil | 0.91506 |
| Opposite English eligibility | 0.88302 |

Labels assume the input order in the earlier Postman requests; the responses do not include input text. These are computed cosine similarities, not accuracy, probabilities or end-to-end product results. The 90% amount reduction scores 0.99792; this motivates hybrid verification. No single similarity cutoff separates all selected equivalent and conflicting pairs.

## 9. Competition and submission
Judging: usefulness to India, end-to-end functioning, quality of results and clarity. ArthGuard's differentiator is cross-language alignment + evidence-based verification + directional knowledge coverage on one bounded system, not another search/chatbot. A live government notice case and Wikipedia contrast demonstrate domain breadth; a benchmark demonstrates measurable contribution. Related work exists, so no world-first or guaranteed-win claims.

Official supplied brief: submit one link (code, README explaining product and all model calls, short evaluation; optional live demo) once by team leader before 6 PM IST, 17 Dec 2026. API access event-only; preserve permitted evaluation artifacts, do not expose credentials or imply service after expiry. Confirm portal/briefing requirements and repository access. See TEAM_RESPONSIBILITIES for schedule and commands.

Evidence: supplied BharatGen problem statement PDF; participant-supplied API FAQ; original ArthGuard Complete Project Proposal and Team Execution Handbook; supplied Postman JSON files Pasted text (2).txt and Pasted text(1).txt, cosine recalculated from original vectors. Candidate data sources not verified; no implementation exists yet.
