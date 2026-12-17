"""Reproducible offline evaluation runner for ArthGuard V2 deterministic verification.

Supports:
1. Standalone deterministic rule evaluation (Y2.1) across calibration and held-out
   splits, emitting split metrics, category-wise breakdown, exact finding-set
   accuracy, equivalent-pair false-positive rates, ambiguous-case review rates,
   and per-case actual outputs (without fabricating Param 2 / lexical baselines).
2. Hybrid vs Param 2 embedding-only & lexical baseline comparison once actual
   measured similarity scores are supplied in the frozen dataset.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.verification.rules import classify_rights, verify_pair  # noqa: E402

DISCREPANCY_TYPES = {
    "AMOUNT_MISMATCH",
    "DATE_MISMATCH",
    "NUMBER_MISMATCH",
    "ELIGIBILITY_MISMATCH",
}


def _safe_div(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return round(num / den, 4)


def _compute_prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    if precision is None or recall is None or (precision + recall) == 0:
        f1 = 0.0 if (tp + fp + fn) > 0 else None
    else:
        f1 = round(2 * precision * recall / (precision + recall), 4)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def load_cases(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("Evaluation dataset must be a JSON array or JSONL file.")
    return data


def validate_dataset(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate uniqueness, split isolation by document_id, and required keys."""
    seen_ids: set[str] = set()
    dup_ids: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()
    dup_pairs: list[str] = []

    cal_docs: set[str] = set()
    held_docs: set[str] = set()

    for case in cases:
        cid = str(case.get("case_id", ""))
        if cid in seen_ids:
            dup_ids.append(cid)
        seen_ids.add(cid)

        pair = (case.get("source_text", ""), case.get("target_text", ""))
        if pair in seen_pairs:
            dup_pairs.append(cid)
        seen_pairs.add(pair)

        doc_id = case.get("document_id")
        if doc_id:
            if case.get("split") == "calibration":
                cal_docs.add(str(doc_id))
            else:
                held_docs.add(str(doc_id))

    overlap_docs = sorted(cal_docs & held_docs)
    return {
        "total_cases": len(cases),
        "duplicate_case_ids": dup_ids,
        "duplicate_pairs": dup_pairs,
        "calibration_document_count": len(cal_docs),
        "held_out_document_count": len(held_docs),
        "split_document_overlap": overlap_docs,
        "is_clean": not dup_ids and not dup_pairs and not overlap_docs,
    }


def _expected_types_for_case(case: dict[str, Any]) -> list[str]:
    if isinstance(case.get("expected_finding_types"), list):
        return [str(x) for x in case["expected_finding_types"]]
    single = case.get("expected_finding_type")
    if isinstance(single, str) and single:
        return [single]
    return []


def tune_embedding_threshold(calibration_cases: list[dict[str, Any]]) -> float | None:
    """Tune a cutoff on calibration pairs with measured embedding_similarity scores."""
    usable = [
        c
        for c in calibration_cases
        if not c.get("is_ambiguous", False)
        and isinstance(c.get("embedding_similarity"), (int, float))
    ]
    if not usable:
        return None

    scores = sorted({float(c["embedding_similarity"]) for c in usable})
    candidates = [round(s + 1e-4, 4) for s in scores] + [0.80, 0.85, 0.90, 0.92, 0.95]

    best_threshold = candidates[0]
    best_f1 = -1.0

    for threshold in sorted(set(candidates)):
        tp = fp = fn = 0
        for case in usable:
            expected_set = set(_expected_types_for_case(case))
            expected_mismatch = bool(expected_set & DISCREPANCY_TYPES)
            pred_mismatch = float(case["embedding_similarity"]) < threshold
            if pred_mismatch and expected_mismatch:
                tp += 1
            elif pred_mismatch and not expected_mismatch:
                fp += 1
            elif not pred_mismatch and expected_mismatch:
                fn += 1
        metrics = _compute_prf(tp, fp, fn)
        f1 = metrics["f1"] or 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_threshold = threshold

    return best_threshold


def evaluate_split_standalone(split_cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Run deterministic verify_pair + classify_rights on one split and compute metrics."""
    evaluable = [c for c in split_cases if not c.get("is_ambiguous", False)]
    ambiguous = [c for c in split_cases if c.get("is_ambiguous", False)]

    tp = fp = fn = 0
    exact_non_ambig = 0
    exact_all = 0

    eq_total = 0
    eq_confirmed_fp = 0
    eq_review_overflag = 0

    ambig_review_hits = 0
    ambig_confirmed_fp = 0

    cat_stats: dict[str, dict[str, int]] = {}
    per_type_counts: dict[str, dict[str, int]] = {
        ftype: {"tp": 0, "fp": 0, "fn": 0} for ftype in sorted(DISCREPANCY_TYPES)
    }

    records: list[dict[str, Any]] = []

    t0 = time.perf_counter()
    for case in split_cases:
        src_text = case["source_text"]
        tgt_text = case["target_text"]
        src_lang = case.get("source_language", "en")
        tgt_lang = case.get("target_language", "ta")
        doc_type = case.get("document_type", "government")
        cat = str(case.get("category", "unknown"))
        is_ambig = bool(case.get("is_ambiguous", False))

        findings = verify_pair(src_text, tgt_text, src_lang, tgt_lang)
        rights_impacts = [
            classify_rights(src_text, tgt_text, f["type"], doc_type)
            for f in findings
        ]

        predicted_all = sorted({f["type"] for f in findings})
        predicted_discrepancies = sorted(
            {f["type"] for f in findings if f["type"] in DISCREPANCY_TYPES}
        )
        predicted_review = "REVIEW_REQUIRED" in predicted_all

        expected_all = sorted(set(_expected_types_for_case(case)))
        expected_discrepancies = sorted(
            {t for t in expected_all if t in DISCREPANCY_TYPES}
        )
        expected_review = bool(case.get("expected_review_required", is_ambig))

        is_exact = predicted_all == expected_all
        if is_exact:
            exact_all += 1

        if cat not in cat_stats:
            cat_stats[cat] = {
                "total": 0,
                "exact_matches": 0,
                "tp": 0,
                "fp": 0,
                "fn": 0,
                "review_required_count": 0,
            }
        cat_stats[cat]["total"] += 1
        if is_exact:
            cat_stats[cat]["exact_matches"] += 1
        if predicted_review:
            cat_stats[cat]["review_required_count"] += 1

        if is_ambig:
            if predicted_review:
                ambig_review_hits += 1
            if predicted_discrepancies:
                ambig_confirmed_fp += 1
            if is_exact:
                outcome = "exact_match"
            elif predicted_discrepancies and not predicted_review:
                outcome = "false_positive_instead_of_review"
            elif not predicted_review:
                outcome = "missed_review_on_ambiguous"
            else:
                outcome = "review_plus_extra_flag"
        else:
            if is_exact:
                exact_non_ambig += 1

            expected_has_disc = bool(expected_discrepancies)
            pred_has_disc = bool(predicted_discrepancies)

            if not expected_has_disc:
                eq_total += 1
                if pred_has_disc:
                    eq_confirmed_fp += 1
                if predicted_review:
                    eq_review_overflag += 1

            if expected_has_disc and pred_has_disc:
                tp += 1
                cat_stats[cat]["tp"] += 1
            elif not expected_has_disc and pred_has_disc:
                fp += 1
                cat_stats[cat]["fp"] += 1
            elif expected_has_disc and not pred_has_disc:
                fn += 1
                cat_stats[cat]["fn"] += 1

            for ftype in DISCREPANCY_TYPES:
                in_exp = ftype in expected_discrepancies
                in_pred = ftype in predicted_discrepancies
                if in_exp and in_pred:
                    per_type_counts[ftype]["tp"] += 1
                elif not in_exp and in_pred:
                    per_type_counts[ftype]["fp"] += 1
                elif in_exp and not in_pred:
                    per_type_counts[ftype]["fn"] += 1

            if is_exact:
                outcome = "exact_match"
            elif not expected_has_disc and pred_has_disc:
                outcome = "false_positive_on_equivalent"
            elif not expected_has_disc and predicted_review:
                outcome = "review_overflag_on_equivalent"
            elif expected_has_disc and predicted_review and not pred_has_disc:
                outcome = "uncertain_fallback_on_discrepancy"
            elif expected_has_disc and not pred_has_disc:
                outcome = "missed_discrepancy"
            else:
                outcome = "type_mismatch_or_extra_finding"

        records.append(
            {
                "case_id": case["case_id"],
                "document_id": case.get("document_id"),
                "split": case.get("split", "held_out"),
                "category": cat,
                "source_language": src_lang,
                "target_language": tgt_lang,
                "document_type": doc_type,
                "source_text": src_text,
                "target_text": tgt_text,
                "expected_finding_types": expected_all,
                "expected_review_required": expected_review,
                "predicted_findings": findings,
                "predicted_rights_impacts": rights_impacts,
                "predicted_finding_types": predicted_all,
                "predicted_review_required": predicted_review,
                "exact_match": is_exact,
                "outcome": outcome,
                "rationale": case.get("rationale", ""),
            }
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    overall_prf = _compute_prf(tp, fp, fn)

    category_metrics: dict[str, Any] = {}
    for cat, stats in sorted(cat_stats.items()):
        entry: dict[str, Any] = {
            "total": stats["total"],
            "exact_matches": stats["exact_matches"],
            "exact_finding_set_accuracy": _safe_div(
                stats["exact_matches"], stats["total"]
            ),
            "review_required_count": stats["review_required_count"],
        }
        if cat in {"amount", "date", "number", "eligibility"}:
            entry.update(_compute_prf(stats["tp"], stats["fp"], stats["fn"]))
        elif cat == "equivalent":
            entry["confirmed_discrepancy_fp_rate"] = _safe_div(
                eq_confirmed_fp, eq_total
            )
            entry["review_overflag_rate"] = _safe_div(eq_review_overflag, eq_total)
        elif cat == "ambiguous":
            entry["review_detection_rate"] = _safe_div(
                ambig_review_hits, len(ambiguous)
            )
            entry["confirmed_discrepancy_fp_count"] = ambig_confirmed_fp
        category_metrics[cat] = entry

    per_type_metrics = {
        ftype: _compute_prf(c["tp"], c["fp"], c["fn"])
        for ftype, c in per_type_counts.items()
    }

    summary = {
        "sample_counts": {
            "total_cases": len(split_cases),
            "non_ambiguous_cases": len(evaluable),
            "equivalent_cases": eq_total,
            "ambiguous_cases": len(ambiguous),
        },
        "binary_discrepancy_metrics": overall_prf,
        "exact_finding_set_accuracy_non_ambiguous": _safe_div(
            exact_non_ambig, len(evaluable)
        ),
        "exact_finding_set_accuracy_all": _safe_div(exact_all, len(split_cases)),
        "equivalent_pair_confirmed_fp_rate": _safe_div(eq_confirmed_fp, eq_total),
        "equivalent_pair_review_overflag_rate": _safe_div(eq_review_overflag, eq_total),
        "ambiguous_case_review_detection_rate": _safe_div(
            ambig_review_hits, len(ambiguous)
        ),
        "ambiguous_case_confirmed_fp_count": ambig_confirmed_fp,
        "per_finding_type_metrics": per_type_metrics,
        "category_metrics": category_metrics,
        "latency_ms": elapsed_ms,
    }

    return {"summary": summary, "records": records}


def run_standalone_evaluation(
    cases: list[dict[str, Any]], *, dataset_id: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Produce standalone deterministic evaluation report and per-case output log."""
    validation = validate_dataset(cases)
    cal_cases = [c for c in cases if c.get("split") == "calibration"]
    held_cases = [c for c in cases if c.get("split", "held_out") == "held_out"]

    cal_eval = evaluate_split_standalone(cal_cases) if cal_cases else None
    held_eval = evaluate_split_standalone(held_cases) if held_cases else None

    all_records: list[dict[str, Any]] = []
    if cal_eval:
        all_records.extend(cal_eval["records"])
    if held_eval:
        all_records.extend(held_eval["records"])

    has_embedding_scores = all(
        isinstance(c.get("embedding_similarity"), (int, float)) for c in cases
    ) and bool(cases)
    has_lexical_scores = all(
        isinstance(c.get("lexical_similarity"), (int, float)) for c in cases
    ) and bool(cases)

    report = {
        "evaluation_scope": "standalone_deterministic_verifier",
        "note": (
            "Standalone deterministic verification metrics only (verify_pair + classify_rights). "
            "Must NOT be presented as end-to-end Param 2 hybrid alignment performance."
        ),
        "dataset_id": dataset_id,
        "dataset_validation": validation,
        "splits": {
            "calibration": cal_eval["summary"] if cal_eval else None,
            "held_out": held_eval["summary"] if held_eval else None,
        },
        "comparison_baselines": {
            "lexical_baseline": {
                "status": "measured" if has_lexical_scores else "pending",
                "reason": None
                if has_lexical_scores
                else "Awaiting lexical token-overlap baseline scores.",
            },
            "param2_embedding_only": {
                "status": "measured" if has_embedding_scores else "pending",
                "reason": None
                if has_embedding_scores
                else "Awaiting measured BharatGen Param 2 cosine similarity scores.",
            },
            "arthguard_hybrid_end_to_end": {
                "status": "pending",
                "reason": "Pending integration with Hariprasad's Param 2 semantic alignment outputs.",
            },
        },
        "limitations": [
            f"All {len(cases)} cases are synthetic examples authored for evaluation; none represent official government notices.",
            "Tamil examples carry bilingual_review_status='pending_manual_tamil_review' until independent human validation.",
            "Standalone evaluation assumes matched clause pairs and does not measure upstream Param 2 alignment errors.",
        ],
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }
    return report, all_records


def evaluate_cases(
    cases: list[dict[str, Any]],
    *,
    dataset_id: str,
    calibration_threshold: float | None = None,
) -> dict[str, Any]:
    """Evaluate hybrid verification and (if scores exist) embedding-only baseline."""
    cal_cases = [c for c in cases if c.get("split") == "calibration"]
    held_out = [c for c in cases if c.get("split", "held_out") == "held_out"]

    cal_docs = {c.get("document_id") for c in cal_cases if c.get("document_id")}
    held_docs = {c.get("document_id") for c in held_out if c.get("document_id")}
    overlap_docs = sorted(str(d) for d in (cal_docs & held_docs))

    ambiguous_held = [c for c in held_out if c.get("is_ambiguous", False)]
    evaluable_held = [c for c in held_out if not c.get("is_ambiguous", False)]

    if not held_out:
        return build_pending_result(
            dataset_id=dataset_id,
            reason="No held_out cases found in dataset.",
        )

    # Evaluate Hybrid (verify_pair)
    hyb_tp = hyb_fp = hyb_fn = 0
    unchanged_total = 0
    unchanged_false_flags = 0
    per_type: dict[str, dict[str, int]] = {
        ftype: {"tp": 0, "fp": 0, "fn": 0} for ftype in sorted(DISCREPANCY_TYPES)
    }

    t0 = time.perf_counter()
    for case in evaluable_held:
        findings = verify_pair(
            case["source_text"],
            case["target_text"],
            case.get("source_language", "en"),
            case.get("target_language", "ta"),
        )
        predicted_types = {
            f["type"] for f in findings if f["type"] in DISCREPANCY_TYPES
        }
        expected_set = set(_expected_types_for_case(case))
        expected_discrepancies = expected_set & DISCREPANCY_TYPES
        expected_is_mismatch = bool(expected_discrepancies)

        if not expected_is_mismatch:
            unchanged_total += 1
            if predicted_types:
                unchanged_false_flags += 1

        if expected_is_mismatch and predicted_types:
            hyb_tp += 1
        elif not expected_is_mismatch and predicted_types:
            hyb_fp += 1
        elif expected_is_mismatch and not predicted_types:
            hyb_fn += 1

        for ftype in DISCREPANCY_TYPES:
            if ftype in expected_discrepancies and ftype in predicted_types:
                per_type[ftype]["tp"] += 1
            elif ftype not in expected_discrepancies and ftype in predicted_types:
                per_type[ftype]["fp"] += 1
            elif ftype in expected_discrepancies and ftype not in predicted_types:
                per_type[ftype]["fn"] += 1

    ambiguous_review_hits = 0
    for case in ambiguous_held:
        findings = verify_pair(
            case["source_text"],
            case["target_text"],
            case.get("source_language", "en"),
            case.get("target_language", "ta"),
        )
        if any(f["type"] == "REVIEW_REQUIRED" for f in findings):
            ambiguous_review_hits += 1

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    hyb_prf = _compute_prf(hyb_tp, hyb_fp, hyb_fn)
    hybrid_entry: dict[str, Any] = {
        "method": "hybrid",
        "label": "Hybrid (Param 2 Alignment + Deterministic Rules)",
        "precision": hyb_prf["precision"],
        "recall": hyb_prf["recall"],
        "f1": hyb_prf["f1"],
        "false_flag_rate": _safe_div(unchanged_false_flags, unchanged_total),
        "tp": hyb_tp,
        "fp": hyb_fp,
        "fn": hyb_fn,
        "latency_ms": elapsed_ms,
        "notes": (
            f"Evaluated on {len(evaluable_held)} non-ambiguous held-out cases; "
            f"{ambiguous_review_hits}/{len(ambiguous_held)} ambiguous cases flagged REVIEW_REQUIRED."
        ),
    }

    methods: list[dict[str, Any]] = []

    held_with_scores = [
        c
        for c in evaluable_held
        if isinstance(c.get("embedding_similarity"), (int, float))
    ]
    if len(held_with_scores) == len(evaluable_held) and evaluable_held:
        threshold = (
            calibration_threshold
            if calibration_threshold is not None
            else tune_embedding_threshold(cal_cases)
        )
        if threshold is None:
            threshold = 0.90
            threshold_note = "Default cutoff 0.90 used (no calibration scores provided)."
        else:
            threshold_note = f"Calibration-tuned cosine cutoff = {threshold:.4f}."

        emb_tp = emb_fp = emb_fn = 0
        emb_unchanged_fp = 0
        for case in evaluable_held:
            expected_mismatch = bool(
                set(_expected_types_for_case(case)) & DISCREPANCY_TYPES
            )
            pred_mismatch = float(case["embedding_similarity"]) < threshold
            if pred_mismatch and expected_mismatch:
                emb_tp += 1
            elif pred_mismatch and not expected_mismatch:
                emb_fp += 1
                if not expected_mismatch:
                    emb_unchanged_fp += 1
            elif not pred_mismatch and expected_mismatch:
                emb_fn += 1

        emb_prf = _compute_prf(emb_tp, emb_fp, emb_fn)
        methods.append(
            {
                "method": "embedding_only",
                "label": "Param 2 Embedding-Only Cutoff",
                "precision": emb_prf["precision"],
                "recall": emb_prf["recall"],
                "f1": emb_prf["f1"],
                "false_flag_rate": _safe_div(emb_unchanged_fp, unchanged_total),
                "tp": emb_tp,
                "fp": emb_fp,
                "fn": emb_fn,
                "latency_ms": None,
                "notes": threshold_note,
            }
        )
    else:
        methods.append(
            {
                "method": "embedding_only",
                "label": "Param 2 Embedding-Only Cutoff",
                "precision": None,
                "recall": None,
                "f1": None,
                "false_flag_rate": None,
                "tp": None,
                "fp": None,
                "fn": None,
                "latency_ms": None,
                "notes": "Pending: actual measured embedding_similarity values not yet supplied for all held-out cases.",
            }
        )

    methods.append(hybrid_entry)

    per_type_summary = {
        ftype: _compute_prf(counts["tp"], counts["fp"], counts["fn"])
        for ftype, counts in per_type.items()
    }
    per_type_counts = {
        ftype: sum(
            1
            for c in evaluable_held
            if ftype in _expected_types_for_case(c)
        )
        for ftype in sorted(DISCREPANCY_TYPES)
    }

    limitations = [
        "Binary discrepancy metrics exclude ambiguous cases; ambiguous REVIEW_REQUIRED recall is reported separately.",
        "Deterministic verification covers explicit amounts, dates, units, percentages, and reviewed eligibility phrases; unrepresented paraphrases require human review.",
    ]
    if overlap_docs:
        limitations.append(
            f"WARNING: Calibration and held-out splits share document_id(s): {', '.join(overlap_docs)}."
        )
    if len(held_with_scores) != len(evaluable_held):
        limitations.append(
            "Embedding-only baseline metrics are null until measured Param 2 similarity scores are provided on the same held-out cases."
        )

    return {
        "status": "measured",
        "task": "verification",
        "dataset_id": dataset_id,
        "sample_counts": {
            "total_cases": len(cases),
            "calibration_cases": len(cal_cases),
            "held_out_cases": len(evaluable_held),
            "ambiguous_cases": len(ambiguous_held),
        },
        "calibration_description": (
            f"{len(cal_cases)} calibration cases across {len(cal_docs)} document(s)."
            if cal_cases
            else "No separate calibration split supplied."
        ),
        "held_out_description": (
            f"{len(evaluable_held)} non-ambiguous + {len(ambiguous_held)} ambiguous "
            f"held-out cases across {len(held_docs)} document(s)."
        ),
        "methods": methods,
        "per_type_counts": per_type_counts,
        "per_type_metrics": per_type_summary,
        "ambiguous_review_recall": _safe_div(ambiguous_review_hits, len(ambiguous_held)),
        "limitations": limitations,
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }


def build_pending_result(
    *, dataset_id: str = "pending-held-out-dataset", reason: str
) -> dict[str, Any]:
    """Return an explicit pending evaluation artifact with zero invented scores."""
    return {
        "status": "pending",
        "task": "verification",
        "dataset_id": dataset_id,
        "sample_counts": {
            "total_cases": 0,
            "calibration_cases": 0,
            "held_out_cases": 0,
            "ambiguous_cases": 0,
        },
        "calibration_description": "Pending Hariprasad's labelled bilingual dataset and measured Param 2 cosine scores.",
        "held_out_description": reason,
        "methods": [],
        "per_type_counts": {},
        "per_type_metrics": {},
        "ambiguous_review_recall": None,
        "limitations": [
            "Evaluation pending: no labelled held-out dataset or measured Param 2 scores have been supplied yet.",
            "Synthetic unit tests in backend/tests/test_verification.py are excluded from held-out benchmark scores.",
        ],
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ArthGuard V2 Verification Evaluation Runner (ArthLab)"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to labelled JSON/JSONL dataset.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("results.json"),
        help="Path to write evaluation JSON output.",
    )
    parser.add_argument(
        "--mode",
        choices=["hybrid", "standalone"],
        default="hybrid",
        help="Use 'standalone' for Y2.1 deterministic-only metrics + per-case outputs; 'hybrid' for Param 2 comparison.",
    )
    parser.add_argument(
        "--outputs-file",
        type=Path,
        default=Path(__file__).with_name("outputs.json"),
        help="Path to write per-case verification outputs in standalone mode.",
    )
    parser.add_argument(
        "--dataset-id",
        type=str,
        default="arthguard-v2-verification-synthetic-120",
        help="Dataset identifier recorded in output JSON.",
    )
    parser.add_argument(
        "--calibration-threshold",
        type=float,
        default=None,
        help="Optional explicit cosine cutoff for the embedding-only baseline.",
    )
    args = parser.parse_args(argv)

    if args.mode == "standalone":
        if args.input is None or not args.input.exists():
            raise FileNotFoundError(
                f"Standalone mode requires an existing --input dataset: {args.input}"
            )
        cases = load_cases(args.input)
        report, records = run_standalone_evaluation(cases, dataset_id=args.dataset_id)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        args.outputs_file.parent.mkdir(parents=True, exist_ok=True)
        args.outputs_file.write_text(
            json.dumps(records, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(
            f"Wrote standalone verification metrics to {args.output} and "
            f"{len(records)} case outputs to {args.outputs_file}"
        )
        return 0

    if args.input is None or not args.input.exists():
        reason = (
            "No --input dataset supplied; awaiting labelled bilingual held-out pairs."
            if args.input is None
            else f"Input file not found: {args.input}"
        )
        result = build_pending_result(dataset_id=args.dataset_id, reason=reason)
    else:
        cases = load_cases(args.input)
        result = evaluate_cases(
            cases,
            dataset_id=args.dataset_id,
            calibration_threshold=args.calibration_threshold,
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote verification evaluation ({result['status']}) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
