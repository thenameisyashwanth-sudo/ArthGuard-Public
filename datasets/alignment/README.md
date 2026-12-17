# English–Tamil alignment dataset

These fictional English public notices and their Tamil counterparts were authored for alignment evaluation. The labels follow the translations and controlled edits in each case. Independent bilingual review is pending.

| Split | Document families | Cases |
|---|---|---:|
| [Calibration](calibration.json) | Library membership, workshop registration, seed distribution | 6 |
| [Held-out](held_out.json) | Mobile eye clinic, recycling drive, solar rebate | 6 |

Each case contains the two documents as ordered clause arrays. To paste a document into the audit UI, join the clauses with blank lines. All variants of an English source document share a `group_id` and stay in the same split.

- `matches` lists one-based pairs in `[source, target]` order.
- `missing_source_clauses` and `extra_target_clauses` list the one-based positions of unpaired clauses on each side. The runner derives source omissions from `matches`.
- `fact_changes` records the aligned positions and changed values for amounts, dates, and eligibility. Those pairs remain matches for alignment scoring. This runner scores alignment and source omissions. The fact labels and target extras are available for separate checks.
- `scenario_tags` identifies the conditions covered by each variant. Both splits include faithful translations, reordering, omissions, additions, and all three fact-change types.

Run from the repository root. Select thresholds on calibration, then use those same values for the held-out run. The commands below use lexical scoring by default. Add `--live` to explicitly request Param 2 scoring with a permitted key. Record the final thresholds using `--lexical-thresholds CANDIDATE CONFIDENT MARGIN` and `--semantic-thresholds CANDIDATE CONFIDENT MARGIN`.

```powershell
.\backend\.venv\Scripts\python.exe -m evaluation.alignment.run --dataset datasets/alignment/calibration.json --output evaluation/alignment/calibration_results.json
.\backend\.venv\Scripts\python.exe -m evaluation.alignment.run --dataset datasets/alignment/held_out.json --output evaluation/alignment/results.json
```
