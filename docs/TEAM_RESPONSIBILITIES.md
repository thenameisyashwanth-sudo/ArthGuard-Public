# ArthGuard V2 — Team responsibilities and execution runbook
**Hariprasad (Member 1) + Yashwanth (Member 2) • no overnight work • submission 17 Dec, 6 PM IST**

Read PROJECT_SPEC.md and API_CONTRACT.md first. This is self-contained with those files; V2 supersedes V1. Neither member has begun implementation. The repository and all five branches already exist; do not recreate or rename them.

## 1. Shared setup (first 15–20 minutes)
Yashwanth owns the first shared documentation commit. Download the three Markdown files, clone the repository into a writable local folder and create docs/ if missing. Use PowerShell or VS Code terminal. GitHub invitation must be accepted by Hariprasad. Configure Git identity if requested, sign in via Git Credential Manager; never paste a token into a repo URL.
```powershell
git clone https://github.com/thenameisyashwanth-sudo/ArthGuard.git
cd ArthGuard
git fetch origin
git switch develop
git pull --ff-only origin develop
mkdir docs
# Copy the downloaded PROJECT_SPEC.md, API_CONTRACT.md and
# TEAM_RESPONSIBILITIES.md into docs/ using File Explorer.
git add docs/PROJECT_SPEC.md docs/API_CONTRACT.md docs/TEAM_RESPONSIBILITIES.md
git diff --cached
git commit -m "Freeze ArthGuard V2 scope and API contract"
git push origin develop
```
If already cloned, skip clone; if docs exists skip mkdir. Check git status before switching. Add/update .gitignore on develop if needed: .env, .env.*, !.env.example, .venv/, node_modules/, dist/, __pycache__/, .pytest_cache/; include backend/.env.example only with placeholders. README can be updated later by Hariprasad. Share the develop commit SHA with Hariprasad; he can start as soon as docs are pushed. Both check git --version, python --version (3.11+), node -v and npm -v (supported LTS); use agents to install dependencies, not to expose credentials.

Hariprasad:
```powershell
git clone https://github.com/thenameisyashwanth-sudo/ArthGuard.git
cd ArthGuard
git fetch origin
git switch feature/semantic-engine
git merge origin/develop
git push origin feature/semantic-engine
git branch --show-current
```
Yashwanth (same repo, frontend first):
```powershell
git fetch origin
git switch feature/frontend
git merge origin/develop
git push origin feature/frontend
git branch --show-current
```
Existing remote branches are used, not new branches. If switch fails, check git branch -a and use git switch --track origin/<branch> only when no local branch exists. If merge conflict, stop and resolve with teammate, never force push. Yashwanth uses feature/verification-engine for Python verification after committing frontend; clean working tree before switching. Separate worktrees are optional; never allow two agents to edit the same working tree simultaneously.

## 2. Ownership and branches
| Branch | Member and owned paths |
|---|---|
| main | Stable release only; final PR from develop |
| develop | Shared integration and docs; edits agreed |
| feature/semantic-engine | Hariprasad: backend/app/main.py, backend/app/semantic/, requirements.txt, backend/tests/test_semantic.py, datasets/, evaluation/alignment/, README model inventory |
| feature/frontend | Yashwanth: frontend/, UI tests, demo/report, copied measured evaluation JSON |
| feature/verification-engine | Yashwanth: backend/app/verification/, backend/tests/test_verification.py, evaluation/verification/ |

No other branches needed. No member writes the other's files. Shared dependencies and contract changes by agreement. Hariprasad owns backend orchestration; Yashwanth owns both functions in rules.py. Verify folder layout with both agents. Schema is frozen; additive changes only by mutual agreement.

## 3. Hariprasad H1 — tonight: client and alignment foundation (2–3 h)
Manual: accept invite, sync branch, open local repo in Codex, upload V2 PDFs or point agent to docs/. Access own BharatGen portal/key if permitted; do not share key.
Postman request: POST https://api-3cf4b59f.bharatgen.com/v1/embeddings; Authorization Bearer Token; Content-Type application/json; Body/raw/JSON:
```json
{"model":"param2-embedding","input":["The application deadline is January 31.","விண்ணப்பிக்க கடைசி நாள் ஜனவரி 31.","The weather is pleasant today."]}
```
Send; expect successful JSON with three indexed arrays of 2048 values (observed earlier). If 401/403 verify account/key; 429 wait/backoff; 5xx bounded retry. Record status, timing, count, dimensions, usage; no screenshots with secrets. Optional Postman post-response script (Scripts > Post-response) for the batch:
```javascript
const d = pm.response.json();
pm.test("HTTP 200", () => pm.response.to.have.status(200));
pm.test("3 vectors of length 2048", () => {
  pm.expect(d.data.length).to.eql(3);
  d.data.forEach(x => pm.expect(x.embedding.length).to.eql(2048));
});
console.log("Dimensions:", d.data[0].embedding.length);
console.log("Latency (ms):", pm.response.responseTime);
```
API key is password-like; replace any leaked key. Both members having links does not establish entitlement to separate keys. Communicate blockers promptly.

**Copy-paste H1 into Codex:**
> I am Hariprasad, Member 1. Read docs/PROJECT_SPEC.md, docs/API_CONTRACT.md, docs/TEAM_RESPONSIBILITIES.md completely; V2 supersedes old PDFs. Confirm branch feature/semantic-engine and clean status. Implement my owned FastAPI skeleton (backend/app/main.py, semantic package, requirements.txt, tests), .env.example placeholders and GET /api/health. Implement HTTPX Param 2 client, env loading relative to backend, batch/index ordering, finite 2048 dimension and nonzero checks, L2 normalization, in-memory cache, bounded retries/timeouts, no secret logging. Implement NumPy cosine matrix and SciPy Hungarian assignment with explicit dummy unmatched options, configurable thresholds and near-tie/low confidence uncertain status. No forced pairing; no other AI model. Use mock HTTP in tests and opt-in live smoke script. Do not edit frontend or verification/rules.py. Run tests and report files, commands, actual results, limitations and next steps. Stop after H1; do not commit/push without my review.

Manual: from repo root cd backend; create venv and install dependencies as below. Create backend/.env yourself in editor (copy .env.example, fill real key). Start server; GET /api/health and run opt-in live smoke script as documented by agent. Review git status/diff, tests, confirm .env ignored; commit H1 only after checks. Push branch; share actual sample output and any failures. Example commands once those files exist (adjust only to the actual owned paths):
```powershell
git add backend/app/main.py backend/app/semantic backend/requirements.txt
git add backend/tests/test_semantic.py backend/.env.example
git status
git diff --cached
git commit -m "Implement Param 2 alignment foundation"
git push origin feature/semantic-engine
```
After H2, stage changed owned semantic files, datasets and tests in the same way; do not use git add . if unsure.

## 4. Hariprasad H2 — tomorrow 9–11:30: ingestion, coverage and data
Timebox datasets 60 minutes. Locate 2–3 actual English/Tamil parallel public notices and 2 same-topic Wikipedia pairs; use extracts within 30 clauses. Save provenance in datasets/sources.csv: pair_id, type, language, title, URL, revision/date, access date, reuse/credit, extract boundaries. Never label independent Wikipedia articles as translations. If real government pair unavailable by 10:30, use handcrafted synthetic demo + disclose. Preserve original text and manual headings in UTF-8. Label calibration and held-out cases by original topic/document; controlled variants should not cross splits. Ask Yashwanth to review bilingual labels. Do not copy private user data.

**Copy-paste H2 into Codex:**
> Continue H1 on feature/semantic-engine after reading V2 docs. Build PyMuPDF text extraction, /api/extract and paste fallback; reject scanned/empty/oversized files. Segment English/Tamil bullets/paragraphs/sentences preserving dates/decimals, original text, s/t IDs, optional ## headings and order. Implement /api/audit exactly to frozen V2 schema including optional document_type, title/URL/revision provenance (never fetch URLs), matrix, matched/uncertain/missing_target/extra_target rows, coverage counts/percentages and source section breakdown. Wikipedia gaps are coverage findings, not translation errors. Add configurable thresholds and tests for reordered and missing/extra clauses, ties, empty input, max limits, malformed vectors, CORS and error handling. Core pure functions may inject a test verifier; never commit a dummy production rules module. Wire verify_pair and classify_rights using agreed signatures; if absent until merge, return explicit 503 for live audit. Add source data and manually labelled cases only when supplied; no fabricated real datasets. Save source metadata and fixture labels; run tests and report precise limits. Do not edit Yashwanth files.

Manual: test extraction with text-bearing PDF and scanned/empty fallback; verify stable IDs and original text. Use mock dependency unit tests until verification branch merged. Verify coverage formula by hand (2 source,1 target,1 match -> 50%,100%). Confirm section labels derive from actual source headings.

## 5. Hariprasad H3 — tomorrow 2–4 PM: alignment evaluation and backend integration
**Copy-paste H3 into Codex:**
> Read frozen contract and integrate on develop only after team-approved merges. Verify app calls verify_pair for matched rows and classify_rights on findings, including unmatched; uncertain gets REVIEW_REQUIRED. Wikipedia/general rights_impact=null and neutral UI-compatible findings. Run real Param 2 audit with permitted key; do not fall back to fixtures. Create reproducible evaluation/alignment script on labelled held-out cases comparing lexical overlap and semantic alignment; quantify alignment precision/recall/F1, omission recall, counts, calibration config, latency and usage when available. Save measured results.json and reproducible commands; unknown metrics null, no invented scores. Record model-call inventory (endpoint/model/purpose/input batching/usage), caveats and README run commands. Do not edit frontend or rule implementation. Report regression tests and known failures.

Manual backend run (Windows PowerShell, from repo root):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
Use existing venv if present. Open http://localhost:8000/docs and GET /api/health. POST /api/audit with sample in API_CONTRACT. Expect matrix shape S×T and coverage invariants; actual matches/scores can differ from fixture. If key/config missing expect 503; upstream errors 502; check terminal without exposing secrets. Commit owned paths explicitly and push feature/semantic-engine, PR into develop. After merge, do H3 on develop only during coordinated integration freeze or use semantic branch synced from develop with a new PR. Send Yashwanth actual sample JSON, test summary, dataset metadata and limitations.

## 6. Yashwanth Y1 — tonight: mock-first frontend (2–3 h)
Manual: sync feature/frontend, open repo in Antigravity, upload V2 docs. No API key needed for UI. Do not wait for Hariprasad. 
**Copy-paste Y1 into Antigravity:**
> I am Yashwanth, Member 2. Read all three ArthGuard V2 docs in docs/ first. Verify feature/frontend. Build only frontend/ using React Vite TypeScript Tailwind, optionally shadcn/ui and Recharts. Build one accessible responsive institutional audit workspace: government/Wikipedia/general mode, English/Tamil source/target paste or PDF inputs and optional provenance fields, explicit Live vs Demo, Analyse/loading/error, original evidence side-by-side, stable status/finding labels, severity filters, similarity heatmap and print report. ArthEquity shows reference and target coverage, matched/total and uncertain/unmatched counts, section coverage only when available; label as alignment-based estimate not accuracy. Wikipedia mode calls gaps knowledge gaps/additional knowledge, never translation mistakes. ArthRights cards show null-safe potential impact tags only in government mode; not legal determinations. ArthLab panel accepts actual benchmark JSON or "evaluation pending"; no fake metrics. Build typed fixture matching API_CONTRACT including a synthetic notice and clearly labelled sample Wikipedia-style content fixture. Keep all mock data visibly labelled; no runtime AI, secret or auto fallback. Implement API adapter with VITE_API_BASE_URL; mock mode works now, live integration later. Build and test UI components, report exact commands, changed files and known issues. Do not touch backend or repo shared docs. Stop for review before commit.

Manual: cd frontend; npm install; npm run dev; open http://localhost:5173. Run npm run build and agent-provided tests. Click demo, verify labels/coverage/side-by-side/heading support, mode switch, mobile and print. If frontend looks good commit only frontend (git add frontend; git status; git diff --cached; git commit -m "Build V2 audit workspace"; git push origin feature/frontend). Do not add backend secret. Open PR to develop.

## 7. Yashwanth Y2 — tomorrow 9–11:30: verification and rights
After committing frontend, switch to existing verification branch; sync develop and check status. No backend API needed; test pure functions.
```powershell
git fetch origin
git switch feature/verification-engine
git merge origin/develop
git status
```
**Copy-paste Y2 into Codex:**
> Read the three V2 docs. Confirm feature/verification-engine. Implement ONLY backend/app/verification/rules.py, its package files, backend/tests/test_verification.py and evaluation/verification/ files. Export verify_pair and classify_rights signatures exactly. Use Python stdlib only. Normalize Unicode digits, Indian commas, INR/Rs/rupee and reviewed Tamil forms, comparable dates with English/Tamil month dictionary and explicit units; avoid counting amounts/dates twice. Only flag same type/context with one unambiguous comparable value; multiple/ambiguous/missing values get REVIEW_REQUIRED rather than guessing. Implement narrow bilingual eligibility/negation patterns for comparable clauses; uncertain scopes require review. Each finding has type, severity, nullable source_value/target_value, deterministic explanation and rights_impact null. classify_rights takes both texts (nullable), type and mode, returns one supported government-only impact enum or null; include missing source clauses, no invented harms or legal judgment. Add tests: identical and formatted values, changed amount/date/number, clear negation, ambiguous date/multiple values, unmatched benefit, Wikipedia null, unknown category null. Test independently of Hariprasad's main.py; do not edit semantic or requirements. Prepare held-out deterministic discrepancy evaluation runner, use labelled inputs from Hariprasad, compare embedding-only baseline vs hybrid on same pairs with calibrated threshold and measured precision/recall/F1; no fabricated results. Run tests and report. Stop for review.

Manual: if backend requirements from Hariprasad not yet present, create venv in backend and install pytest for isolated verification tests only; coordinate requirements afterwards. Run .\.venv\Scripts\python.exe -m pytest tests/test_verification.py from backend (adjust to actual path with agreement). Manually check Tamil vocabulary and test misleading negative phrases. Confirm no model calls and output exact schema. Review/commit backend/app/verification/, backend/tests/test_verification.py, evaluation/verification/; push feature/verification-engine and PR to develop. From repo root, once files exist:
```powershell
git add backend/app/verification backend/tests/test_verification.py
git add evaluation/verification
git status
git diff --cached
git commit -m "Implement deterministic verification and rights"
git push origin feature/verification-engine
```
Do not delete or overwrite Hariprasad's files.

## 8. Yashwanth Y3 — tomorrow 11:30–4 PM: connect product and evaluation
Return to frontend branch after committing verification. Coordinate integration with Hariprasad; update from develop once PRs are merged. 
**Copy-paste Y3 into Codex or Antigravity:**
> On team-approved integration branch after V2 merges, inspect actual API schema and frontend adapter. Connect /api/extract (multipart file) and /api/audit JSON, preview extraction and require explicit Live mode. Handle all documented HTTP/network errors; no silent fixture fallback. Verify source/target order, matrix dimensions, nullable fields, coverage counts and section rows. Render findings in correct mode, rights tags only government, original text and source attribution in printable report; allow local reviewed/dismissed notes if time. Populate ArthLab only from measured results JSON with method/sample counts and limitations. Verify live English/Tamil government and Wikipedia examples, including a failure. Run npm run build, tests and browser checks; report actual outcomes. Do not alter shared contract, semantic engine or secrets. Fix minimum necessary; no new AI calls or features.

Manual: set frontend/.env.local VITE_API_BASE_URL=http://localhost:8000, start backend and frontend; select Live, paste sample, inspect Network request and exact result; repeat Postman case. Test dates/amounts/omission/equivalent pair, Wikipedia label/rights null, stop backend -> error, restart, print, mobile. Run held-out verification evaluation, copy only actual results to UI (or serve JSON optional). Review screenshots without keys and final build. Keep mock/pending labels explicit.

## 9. Joint integration (target 11:30 AM–3 PM)
Review PRs individually; merge semantic-engine, verification-engine and frontend **into develop**, not main. Resolve requirements/docs conflicts together; no force pushes. Pull develop on both. Live audit requires verifier functions (no committed fake fallback). Run backend and frontend tests; compare Postman output with UI output. Use coordination freeze: one person edits orchestrator/shared files, other UI. If fixes need branches, sync from develop before work, PR back. Final stable develop -> main PR only after smoke checks. Keep main default and five branches unchanged. For fresh-clone test use a separate folder/clean checkout with own key. 
Joint repair prompt:
> Reproduce the exact failing case on V2 develop, inspect git status/diff and API contract. Make minimal fixes in the agreed owner files, add regression tests, rerun targeted and full checks. Do not change schema silently, hide live errors behind fixtures, invent metrics or add AI models. Report root cause, reproduction and actual results; stop before push.

## 10. Manual acceptance checklist (both)
- Health 200; valid live audit 200; matrix S×T, ordered IDs, coverage M/S and M/T. Check 2/1/1 example (50/100).
- Equivalent English/Tamil pair: no supported mismatch (not certified). Changed amount and date: flag if comparable. Ambiguous date/negation: review required. Reordered clauses: match by meaning. Missing/extra: correct direction. Near tie: uncertain, excluded from M.
- Government omitted fee waiver/benefit: potential impact tag. Wikipedia same-topic extracts: knowledge gap vs additional knowledge, no right tags and no accuracy claim. Marked source sections yield actual section totals; no headings -> no invented categories.
- Text PDF extraction, scanned/empty PDF fallback, size limits, bad API config and upstream errors, CORS; server down -> explicit error, no fake success.
- Frontend keyboard/mobile, original Tamil text readability, matrix labels, print report with provenance and caveats. Ensure no secrets in git diff, logs, screenshots, browser bundle or evaluation artifacts.
- Lab: real held-out labels, baseline and hybrid same cases, sample count and honest limitations; do not conflate preliminary cosine with accuracy. Run npm build and pytest on merged develop.

## 11. Schedule (IST, no overnight)
| Time | Hariprasad | Yashwanth |
|---|---|---|
| Tonight first 20 min | Accept invite, sync V2 | Push docs to develop, sync frontend |
| Remaining 2–3 h total | H1 client + aligner | Y1 mock UI |
| Tomorrow 9–11:30 | H2 ingestion, data, coverage | Y2 rules and rights |
| 11:30–1 | Merge core, integration | Y3 adapter, smoke |
| 1–2 | Lunch/rest | Lunch/rest |
| 2–3 | Live cases, fix backend | Live UI, fix frontend |
| 3–4 | H3 alignment benchmark/README | Verification benchmark/Lab |
| 4–5 | Fresh clone, README/model inventory | Demo/report, submission assets |
| 5–5:30 | Final main PR, submit together | Final checks |
| 5:30–6 | Buffer only | Buffer only |

Target ~10–11 active hours each across both days, approximate not guaranteed. Finish live core by 1 PM; if late cut interactive lab, additional rules, reviewer state, deployment and version watch before sacrificing tests/evaluation. If API unavailable show clearly labelled actual saved demo results if permitted, disclose offline; if no real pair use synthetic labelled; if no PDF text paste; if eligibility uncertain mark review. Never invent live results.

## 12. Submission and demo
Show 2–3 minute story: information inequality → preliminary 0.99792 amount example → run a notice audit (controlled edits labelled) → review missing benefit/date/amount evidence and coverage → switch to real Wikipedia extracts (knowledge gaps not errors) → actual benchmark and limitations. No guaranteed win or certification. If API expiry at 6 PM, include reproducible local instructions and optional recording; do not promise continued live access.

Submit one repository link by registered team leader once before 6 PM IST on 17 Dec. README: problem, four capabilities/priorities, architecture, Python/Node run commands, .env.example, model call inventory, source credits/licences, evaluation commands/actual results, known limitations. Verify code and short evaluation are accessible to judges, check portal/briefing requirements, optional live demo, save submission confirmation. Both verify main, no private keys, no hidden runtime model calls. Hariprasad owns data/backend/alignment results; Yashwanth owns UI/rules/discrepancy results; both sign off.
