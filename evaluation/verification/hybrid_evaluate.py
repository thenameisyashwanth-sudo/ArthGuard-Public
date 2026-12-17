"""End-to-end document-level hybrid evaluation runner for ArthGuard V2.

Distinction from paired-clause standalone evaluation (evaluate.py):
- evaluate.py / baseline_evaluate.py evaluate isolated clause pairs in verification/dataset.json.
- hybrid_evaluate.py runs the ACTUAL production audit pipeline end-to-end:
  1. Constructs source/target Clauses (and validates ingestion segment_document parity).
  2. Obtains BharatGen Param 2 embeddings via Param2Client.from_env() (when --live).
  3. Runs cosine_matrix + assign_matches + verify_pair + classify_rights via build_audit().
  4. Compares full document-level outputs against ground-truth alignment AND discrepancy labels,
     separately diagnosing alignment failures vs. deterministic verification failures.

Run from the repository root:
  # Offline dry-run validation (no API calls; writes dry-run schema, never claims measured results):
  .\\backend\\.venv\\Scripts\\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/held_out.json

  # Live Param 2 execution on calibration/held-out document datasets:
  .\\backend\\.venv\\Scripts\\python.exe -m evaluation.verification.hybrid_evaluate --dataset datasets/alignment/held_out.json --live --output backend/.pytest_cache/hybrid_held_out_results.json --outputs-file backend/.pytest_cache/hybrid_held_out_outputs.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
from numpy.typing import NDArray

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
for _path in (_REPO_ROOT, _BACKEND_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from app.main import load_verifier  # noqa: E402
from app.semantic import param2  # noqa: E402
from app.semantic.alignment import AlignmentThresholds  # noqa: E402
from app.semantic.audit import Verifier, build_audit  # noqa: E402
from app.semantic.ingestion import segment_document  # noqa: E402
from app.semantic.models import AuditRequest, AuditResponse, Clause  # noqa: E402

FACT_CHANGE_TYPE_MAP: dict[str, str] = {
    "amount": "AMOUNT_MISMATCH",
    "amount_mismatch": "AMOUNT_MISMATCH",
    "date": "DATE_MISMATCH",
    "date_mismatch": "DATE_MISMATCH",
    "number": "NUMBER_MISMATCH",
    "number_mismatch": "NUMBER_MISMATCH",
    "eligibility": "ELIGIBILITY_MISMATCH",
    "eligibility_mismatch": "ELIGIBILITY_MISMATCH",
}

DISCREPANCY_TYPES = {
    "AMOUNT_MISMATCH",
    "DATE_MISMATCH",
    "NUMBER_MISMATCH",
    "ELIGIBILITY_MISMATCH",
}

ALL_TRACKED_TYPES = sorted(DISCREPANCY_TYPES | {"MISSING_CLAUSE", "EXTRA_CLAUSE"})


def _safe_div(num: int | float, den: int | float) -> float | None:
    if den <= 0:
        return None
    return round(num / den, 4)


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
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


def _clause_num(clause_id: str | None) -> int | None:
    if not clause_id or len(clause_id) < 2 or not clause_id[1:].isdigit():
        return None
    return int(clause_id[1:])


def normalize_fact_change_type(raw_type: str) -> str:
    key = raw_type.strip().lower()
    if key in FACT_CHANGE_TYPE_MAP:
        return FACT_CHANGE_TYPE_MAP[key]
    raise ValueError(f"Unsupported fact_changes type: {raw_type!r}")


def validate_hybrid_dataset(data: dict[str, Any]) -> dict[str, Any]:
    """Validate split isolation, unique IDs, one-to-one matches, and 1-based labels."""
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list) or not data["cases"]:
        raise ValueError("Hybrid dataset must contain a non-empty 'cases' list.")

    cal_groups = {str(g) for g in data.get("calibration_group_ids", [])}
    seen_ids: set[str] = set()
    case_groups: set[str] = set()

    for case in data["cases"]:
        cid = str(case.get("case_id", "")).strip()
        gid = str(case.get("group_id", "")).strip()
        if not cid or not gid:
            raise ValueError("Every case requires non-empty case_id and group_id.")
        if cid in seen_ids:
            raise ValueError(f"Duplicate case_id: {cid}")
        seen_ids.add(cid)
        case_groups.add(gid)

        src = case.get("source_clauses") or []
        tgt = case.get("target_clauses") or []
        if not src or not tgt:
            raise ValueError(f"Case {cid} must have non-empty source_clauses and target_clauses.")

        s_seen: set[int] = set()
        t_seen: set[int] = set()
        match_pairs: set[tuple[int, int]] = set()
        for pair in case.get("matches", []):
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError(f"Case {cid} contains malformed match entry: {pair!r}")
            s_idx, t_idx = int(pair[0]), int(pair[1])
            if not (1 <= s_idx <= len(src)) or not (1 <= t_idx <= len(tgt)):
                raise ValueError(f"Case {cid} match index out of bounds: {pair!r}")
            if s_idx in s_seen or t_idx in t_seen:
                raise ValueError(f"Case {cid} matches must be one-to-one: {pair!r}")
            s_seen.add(s_idx)
            t_seen.add(t_idx)
            match_pairs.add((s_idx, t_idx))

        for m_idx in case.get("missing_source_clauses", []):
            if not (1 <= int(m_idx) <= len(src)) or int(m_idx) in s_seen:
                raise ValueError(f"Case {cid} invalid missing_source_clauses index: {m_idx}")

        for e_idx in case.get("extra_target_clauses", []):
            if not (1 <= int(e_idx) <= len(tgt)) or int(e_idx) in t_seen:
                raise ValueError(f"Case {cid} invalid extra_target_clauses index: {e_idx}")

        for fc in case.get("fact_changes", []):
            s_idx, t_idx = int(fc["source"]), int(fc["target"])
            if (s_idx, t_idx) not in match_pairs:
                raise ValueError(
                    f"Case {cid} fact_changes pair {(s_idx, t_idx)} must exist in matches."
                )
            normalize_fact_change_type(str(fc["type"]))

    overlap = sorted(cal_groups & case_groups)
    if overlap:
        raise ValueError(
            f"Calibration and evaluation group_ids overlap: {overlap}. Keep splits disjoint."
        )

    return {
        "total_cases": len(data["cases"]),
        "distinct_groups": len(case_groups),
        "calibration_group_overlap": overlap,
    }


class UsageCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.batches: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        if isinstance(record.args, tuple) and record.args and isinstance(record.args[-1], dict):
            self.batches.append(record.args[-1])

    def summary(self) -> dict[str, Any]:
        return {
            "successful_batches": len(self.batches),
            **{
                key: sum(b[key] for b in self.batches)
                if self.batches and all(key in b for b in self.batches)
                else None
                for key in ("prompt_tokens", "total_tokens", "cost")
            },
        }


def _check_segmentation_parity(clauses: list[str], prefix: str) -> bool:
    joined = "\n\n".join(clauses)
    segmented = segment_document(joined, prefix)  # type: ignore[arg-type]
    return [c.text for c in segmented] == clauses


def evaluate_hybrid_dataset(
    data: dict[str, Any],
    *,
    embed_fn: Callable[[list[str]], NDArray[np.float64]],
    thresholds: AlignmentThresholds | None = None,
    verifier: Verifier | None = None,
    execution_mode: str = "live_measured",
    usage: dict[str, Any] | None = None,
    dataset_sha256: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run end-to-end build_audit() across all document cases and compute decomposed metrics."""
    validate_hybrid_dataset(data)
    active_thresholds = thresholds or AlignmentThresholds()
    active_verifier = verifier or load_verifier()
    provenance = data.get("provenance") or {}
    default_src_lang = str(provenance.get("source_language", "en"))
    default_tgt_lang = str(provenance.get("target_language", "ta"))

    # Alignment counters
    align_tp = align_fp = align_fn = 0
    gold_omissions_total = detected_omissions_total = 0
    gold_extras_total = detected_extras_total = 0
    uncertain_pairs_total = 0
    segmentation_mismatches = 0

    # End-to-end discrepancy & finding counters
    disc_tp = disc_fp = disc_fn = 0
    case_bin_tp = case_bin_tn = case_bin_fp = case_bin_fn = 0
    exact_case_matches = 0
    non_ambig_review_count = 0
    ambig_gold_total = 0
    ambig_review_hits = 0

    per_type: dict[str, dict[str, int]] = {
        ftype: {"tp": 0, "fp": 0, "fn": 0} for ftype in ALL_TRACKED_TYPES
    }
    direction_stats: dict[str, dict[str, Any]] = {}
    origin_stats: dict[str, dict[str, Any]] = {}
    cases_with_fact_changes = 0
    cases_without_fact_changes = 0
    alignment_failures: list[dict[str, Any]] = []
    verification_failures: list[dict[str, Any]] = []
    case_outputs: list[dict[str, Any]] = []

    started = perf_counter()

    for case in data["cases"]:
        cid = str(case["case_id"])
        src_texts: list[str] = list(case["source_clauses"])
        tgt_texts: list[str] = list(case["target_clauses"])
        src_lang = str(case.get("source_language", default_src_lang))
        tgt_lang = str(case.get("target_language", default_tgt_lang))
        doc_type = str(case.get("document_type", "government"))
        direction_key = f"{src_lang}->{tgt_lang}"
        is_external = bool(case.get("external_source")) or "external_excerpt" in (
            case.get("scenario_tags") or []
        )
        origin_key = "external_excerpts" if is_external else "synthetic_public_notices"
        if case.get("fact_changes"):
            cases_with_fact_changes += 1
        else:
            cases_without_fact_changes += 1

        for bucket_map, bucket_key in ((direction_stats, direction_key), (origin_stats, origin_key)):
            if bucket_key not in bucket_map:
                bucket_map[bucket_key] = {
                    "cases": 0,
                    "align_tp": 0,
                    "align_fp": 0,
                    "align_fn": 0,
                    "disc_tp": 0,
                    "disc_fp": 0,
                    "disc_fn": 0,
                    "exact_case_matches": 0,
                }
            bucket_map[bucket_key]["cases"] += 1

        seg_ok = _check_segmentation_parity(src_texts, "s") and _check_segmentation_parity(
            tgt_texts, "t"
        )
        if not seg_ok:
            segmentation_mismatches += 1

        src_clauses = [Clause(id=f"s{i}", text=t, section=None) for i, t in enumerate(src_texts, 1)]
        tgt_clauses = [Clause(id=f"t{i}", text=t, section=None) for i, t in enumerate(tgt_texts, 1)]

        request = AuditRequest(
            source_text="\n\n".join(src_texts),
            target_text="\n\n".join(tgt_texts),
            source_language=src_lang,  # type: ignore[arg-type]
            target_language=tgt_lang,  # type: ignore[arg-type]
            document_type=doc_type,  # type: ignore[arg-type]
            source_title=case.get("source_title"),
            target_title=case.get("target_title"),
        )

        vectors = embed_fn([c.text for c in src_clauses + tgt_clauses])
        audit_response: AuditResponse = build_audit(
            request, src_clauses, tgt_clauses, vectors, active_thresholds, active_verifier
        )

        # Predicted alignment decomposition
        pred_matches: set[tuple[int, int]] = set()
        pred_uncertain: set[tuple[int, int]] = set()
        pred_missing: set[int] = set()
        pred_extra: set[int] = set()

        # Predicted finding tuples: (s_idx | None, t_idx | None, finding_type)
        pred_disc_tuples: set[tuple[int, int, str]] = set()
        pred_all_tuples: set[tuple[int | None, int | None, str]] = set()
        pred_review_pairs: set[tuple[int, int]] = set()

        for row in audit_response.alignments:
            s_idx = _clause_num(row.source_id)
            t_idx = _clause_num(row.target_id)
            if row.status == "matched" and s_idx is not None and t_idx is not None:
                pred_matches.add((s_idx, t_idx))
            elif row.status == "uncertain" and s_idx is not None and t_idx is not None:
                pred_uncertain.add((s_idx, t_idx))
                uncertain_pairs_total += 1
            elif row.status == "missing_target" and s_idx is not None:
                pred_missing.add(s_idx)
            elif row.status == "extra_target" and t_idx is not None:
                pred_extra.add(t_idx)

            for finding in row.findings:
                if finding.type in DISCREPANCY_TYPES and s_idx is not None and t_idx is not None:
                    pred_disc_tuples.add((s_idx, t_idx, finding.type))
                    pred_all_tuples.add((s_idx, t_idx, finding.type))
                elif finding.type == "MISSING_CLAUSE" and s_idx is not None:
                    pred_all_tuples.add((s_idx, None, "MISSING_CLAUSE"))
                elif finding.type == "EXTRA_CLAUSE" and t_idx is not None:
                    pred_all_tuples.add((None, t_idx, "EXTRA_CLAUSE"))
                elif finding.type == "REVIEW_REQUIRED" and s_idx is not None and t_idx is not None:
                    pred_review_pairs.add((s_idx, t_idx))

        # Gold decomposition
        gold_matches = {(int(p[0]), int(p[1])) for p in case.get("matches", [])}
        if "missing_source_clauses" in case:
            gold_missing = {int(i) for i in case["missing_source_clauses"]}
        else:
            gold_missing = set(range(1, len(src_texts) + 1)) - {s for s, _ in gold_matches}
        if "extra_target_clauses" in case:
            gold_extra = {int(i) for i in case["extra_target_clauses"]}
        else:
            gold_extra = set(range(1, len(tgt_texts) + 1)) - {t for _, t in gold_matches}

        gold_ambig_pairs = {(int(p[0]), int(p[1])) for p in case.get("ambiguous_pairs", [])}
        ambig_gold_total += len(gold_ambig_pairs)
        ambig_review_hits += len(pred_review_pairs & gold_ambig_pairs)
        non_ambig_review_count += len(pred_review_pairs - gold_ambig_pairs)

        # Alignment scoring
        c_align_tp = len(pred_matches & gold_matches)
        c_align_fp = len(pred_matches - gold_matches)
        c_align_fn = len(gold_matches - pred_matches)
        align_tp += c_align_tp
        align_fp += c_align_fp
        align_fn += c_align_fn
        direction_stats[direction_key]["align_tp"] += c_align_tp
        direction_stats[direction_key]["align_fp"] += c_align_fp
        direction_stats[direction_key]["align_fn"] += c_align_fn
        origin_stats[origin_key]["align_tp"] += c_align_tp
        origin_stats[origin_key]["align_fp"] += c_align_fp
        origin_stats[origin_key]["align_fn"] += c_align_fn

        gold_omissions_total += len(gold_missing)
        detected_omissions_total += len(gold_missing & pred_missing)
        gold_extras_total += len(gold_extra)
        detected_extras_total += len(gold_extra & pred_extra)

        # Gold findings
        gold_disc_tuples: set[tuple[int, int, str]] = {
            (
                int(fc["source"]),
                int(fc["target"]),
                normalize_fact_change_type(str(fc["type"])),
            )
            for fc in case.get("fact_changes", [])
        }
        gold_all_tuples: set[tuple[int | None, int | None, str]] = set(gold_disc_tuples)
        for s_idx in gold_missing:
            gold_all_tuples.add((s_idx, None, "MISSING_CLAUSE"))
        for t_idx in gold_extra:
            gold_all_tuples.add((None, t_idx, "EXTRA_CLAUSE"))
        for s_idx, t_idx in gold_ambig_pairs:
            gold_all_tuples.add((s_idx, t_idx, "REVIEW_REQUIRED"))

        pred_eval_tuples = set(pred_all_tuples)
        for s_idx, t_idx in pred_review_pairs:
            pred_eval_tuples.add((s_idx, t_idx, "REVIEW_REQUIRED"))

        is_exact_case = pred_eval_tuples == gold_all_tuples
        if is_exact_case:
            exact_case_matches += 1
            direction_stats[direction_key]["exact_case_matches"] += 1
            origin_stats[origin_key]["exact_case_matches"] += 1

        # Discrepancy P/R/F1
        c_disc_tp = len(pred_disc_tuples & gold_disc_tuples)
        c_disc_fp = len(pred_disc_tuples - gold_disc_tuples)
        c_disc_fn = len(gold_disc_tuples - pred_disc_tuples)
        disc_tp += c_disc_tp
        disc_fp += c_disc_fp
        disc_fn += c_disc_fn
        direction_stats[direction_key]["disc_tp"] += c_disc_tp
        direction_stats[direction_key]["disc_fp"] += c_disc_fp
        direction_stats[direction_key]["disc_fn"] += c_disc_fn
        origin_stats[origin_key]["disc_tp"] += c_disc_tp
        origin_stats[origin_key]["disc_fp"] += c_disc_fp
        origin_stats[origin_key]["disc_fn"] += c_disc_fn

        # Binary case-level discrepancy accuracy
        gold_has_disc = bool(gold_disc_tuples)
        pred_has_disc = bool(pred_disc_tuples)
        if gold_has_disc and pred_has_disc:
            case_bin_tp += 1
        elif not gold_has_disc and not pred_has_disc:
            case_bin_tn += 1
        elif not gold_has_disc and pred_has_disc:
            case_bin_fp += 1
        else:
            case_bin_fn += 1

        # Per-type TP/FP/FN across all tracked types
        for ftype in ALL_TRACKED_TYPES:
            g_set = {item for item in gold_all_tuples if item[2] == ftype}
            p_set = {item for item in pred_all_tuples if item[2] == ftype}
            per_type[ftype]["tp"] += len(g_set & p_set)
            per_type[ftype]["fp"] += len(p_set - g_set)
            per_type[ftype]["fn"] += len(g_set - p_set)

        # Decompose failures: alignment vs. verification
        case_align_fails: list[dict[str, Any]] = []
        case_verif_fails: list[dict[str, Any]] = []
        if not seg_ok:
            case_align_fails.append({"kind": "segmentation_split"})

        for pair in sorted(gold_matches - pred_matches):
            reason = "uncertain_instead_of_matched" if pair in pred_uncertain else "missed_alignment"
            case_align_fails.append({"kind": reason, "gold_pair": list(pair)})
        for pair in sorted(pred_matches - gold_matches):
            case_align_fails.append({"kind": "spurious_alignment", "predicted_pair": list(pair)})

        for s_idx, t_idx, ftype in sorted(gold_disc_tuples - pred_disc_tuples):
            if (s_idx, t_idx) in pred_matches:
                case_verif_fails.append(
                    {
                        "kind": "missed_discrepancy_on_aligned_pair",
                        "pair": [s_idx, t_idx],
                        "expected_type": ftype,
                        "source_text": src_texts[s_idx - 1],
                        "target_text": tgt_texts[t_idx - 1],
                    }
                )
            else:
                case_align_fails.append(
                    {
                        "kind": "missed_discrepancy_due_to_alignment",
                        "pair": [s_idx, t_idx],
                        "expected_type": ftype,
                    }
                )

        for s_idx, t_idx, ftype in sorted(pred_disc_tuples - gold_disc_tuples):
            if (s_idx, t_idx) in gold_matches:
                case_verif_fails.append(
                    {
                        "kind": "false_positive_on_aligned_pair",
                        "pair": [s_idx, t_idx],
                        "predicted_type": ftype,
                        "source_text": src_texts[s_idx - 1],
                        "target_text": tgt_texts[t_idx - 1],
                    }
                )
            else:
                case_align_fails.append(
                    {
                        "kind": "false_positive_from_misaligned_pair",
                        "pair": [s_idx, t_idx],
                        "predicted_type": ftype,
                    }
                )

        alignment_failures.extend({"case_id": cid, **item} for item in case_align_fails)
        verification_failures.extend({"case_id": cid, **item} for item in case_verif_fails)

        case_outputs.append(
            {
                "case_id": cid,
                "group_id": case["group_id"],
                "language_pair": direction_key,
                "document_type": doc_type,
                "segmentation_preserved": seg_ok,
                "exact_finding_set_match": is_exact_case,
                "alignment_failures": case_align_fails,
                "verification_failures": case_verif_fails,
                "audit_response": audit_response.model_dump(mode="json"),
            }
        )

    elapsed_ms = round((perf_counter() - started) * 1000, 2)
    total_cases = len(data["cases"])
    no_disc_cases = case_bin_tn + case_bin_fp

    direction_metrics: dict[str, Any] = {}
    for dkey, dstat in sorted(direction_stats.items()):
        direction_metrics[dkey] = {
            "cases": dstat["cases"],
            "alignment": _prf(dstat["align_tp"], dstat["align_fp"], dstat["align_fn"]),
            "discrepancy": _prf(dstat["disc_tp"], dstat["disc_fp"], dstat["disc_fn"]),
            "exact_case_finding_set_accuracy": _safe_div(
                dstat["exact_case_matches"], dstat["cases"]
            ),
        }

    origin_metrics: dict[str, Any] = {}
    for okey, ostat in sorted(origin_stats.items()):
        origin_metrics[okey] = {
            "cases": ostat["cases"],
            "alignment": _prf(ostat["align_tp"], ostat["align_fp"], ostat["align_fn"]),
            "discrepancy": _prf(ostat["disc_tp"], ostat["disc_fp"], ostat["disc_fn"]),
            "exact_case_finding_set_accuracy": _safe_div(
                ostat["exact_case_matches"], ostat["cases"]
            ),
        }

    report = {
        "status": execution_mode,
        "evaluation_scope": "document_level_end_to_end_hybrid",
        "model": param2.MODEL,
        "dataset_id": data.get("dataset_id", "unknown"),
        "dataset_sha256": dataset_sha256,
        "split": data.get("split", "unknown"),
        "thresholds": asdict(active_thresholds),
        "sample_counts": {
            "total_cases": total_cases,
            "calibration_cases": total_cases if data.get("split") == "calibration" else 0,
            "held_out_cases": total_cases if data.get("split") != "calibration" else 0,
            "cases_with_fact_change_labels": cases_with_fact_changes,
            "cases_without_discrepancy_edits": cases_without_fact_changes,
            "source_clauses": sum(len(c["source_clauses"]) for c in data["cases"]),
            "target_clauses": sum(len(c["target_clauses"]) for c in data["cases"]),
            "gold_aligned_pairs": sum(len(c.get("matches", [])) for c in data["cases"]),
            "gold_discrepancies": sum(len(c.get("fact_changes", [])) for c in data["cases"]),
            "gold_missing_clauses": gold_omissions_total,
            "gold_extra_clauses": gold_extras_total,
            "ambiguous_pairs": ambig_gold_total,
        },
        "alignment_metrics": {
            **_prf(align_tp, align_fp, align_fn),
            "gold_source_omissions": gold_omissions_total,
            "detected_source_omissions": detected_omissions_total,
            "omission_recall": _safe_div(detected_omissions_total, gold_omissions_total),
            "gold_extra_targets": gold_extras_total,
            "detected_extra_targets": detected_extras_total,
            "extra_target_recall": _safe_div(detected_extras_total, gold_extras_total),
            "uncertain_pairs": uncertain_pairs_total,
            "segmentation_mismatch_cases": segmentation_mismatches,
        },
        "verification_metrics": {
            "discrepancy": _prf(disc_tp, disc_fp, disc_fn),
            "case_binary_discrepancy": {
                "tp": case_bin_tp,
                "tn": case_bin_tn,
                "fp": case_bin_fp,
                "fn": case_bin_fn,
                "accuracy": _safe_div(case_bin_tp + case_bin_tn, total_cases),
                "no_discrepancy_false_positive_rate": _safe_div(case_bin_fp, no_disc_cases),
            },
            "exact_case_finding_set_accuracy": _safe_div(exact_case_matches, total_cases),
            "per_type_metrics": {
                ftype: _prf(stats["tp"], stats["fp"], stats["fn"])
                for ftype, stats in per_type.items()
            },
            "review_required_outcomes": {
                "non_ambiguous_review_count": non_ambig_review_count,
                "ambiguous_gold_count": ambig_gold_total,
                "ambiguous_review_hits": ambig_review_hits,
                "ambiguous_review_recall": _safe_div(ambig_review_hits, ambig_gold_total),
            },
        },
        "direction_metrics": direction_metrics,
        "origin_metrics": origin_metrics,
        "failure_decomposition": {
            "alignment_failure_count": len(alignment_failures),
            "verification_failure_count": len(verification_failures),
            "alignment_failures": alignment_failures,
            "verification_failures": verification_failures,
        },
        "usage": usage,
        "elapsed_ms": elapsed_ms,
        "limitations": [
            "Document-level hybrid metrics measure the full alignment + verification pipeline and are distinct from isolated paired-clause benchmarks.",
            "Deterministic verification runs only on confidently matched pairs; upstream alignment omissions/uncertainty propagate into missed discrepancies and are broken out under failure_decomposition.",
            "Authored synthetic datasets remain subject to independent bilingual review and cover only annotated ground-truth directions/domains.",
        ],
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }
    return report, case_outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="Document-level dataset JSON.")
    parser.add_argument("--output", type=Path, default=None, help="Path for summary JSON report.")
    parser.add_argument(
        "--outputs-file",
        type=Path,
        default=None,
        help="Optional path to save full per-case AuditResponse outputs.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Call BharatGen Param 2 API via Param2Client.from_env(). Required for real metrics.",
    )
    parser.add_argument(
        "--thresholds",
        type=float,
        nargs=3,
        metavar=("CANDIDATE", "CONFIDENT", "MARGIN"),
        default=(0.65, 0.80, 0.03),
        help="Frozen calibration alignment thresholds.",
    )
    args = parser.parse_args(argv)

    raw_bytes = args.dataset.read_bytes()
    data = json.loads(raw_bytes.decode("utf-8"))
    validate_hybrid_dataset(data)
    thresholds = AlignmentThresholds(*args.thresholds)
    sha = hashlib.sha256(raw_bytes).hexdigest()

    if not args.live:
        summary = {
            "status": "live_not_enabled",
            "evaluation_scope": "document_level_end_to_end_hybrid",
            "dataset_id": data.get("dataset_id", "unknown"),
            "dataset_sha256": sha,
            "split": data.get("split", "unknown"),
            "thresholds": asdict(thresholds),
            "sample_counts": {
                "total_cases": len(data["cases"]),
                "source_clauses": sum(len(c["source_clauses"]) for c in data["cases"]),
                "target_clauses": sum(len(c["target_clauses"]) for c in data["cases"]),
                "gold_aligned_pairs": sum(len(c.get("matches", [])) for c in data["cases"]),
                "gold_discrepancies": sum(len(c.get("fact_changes", [])) for c in data["cases"]),
            },
            "notes": "Dry-run validation succeeded. Pass --live with BHARATGEN_API_KEY configured to measure Param 2 hybrid performance.",
            "measured_at": datetime.now(timezone.utc).isoformat(),
        }
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        print(f"Validated {args.dataset} ({summary['sample_counts']['total_cases']} cases). Status: live_not_enabled.")
        return 0

    capture = UsageCapture()
    logger = param2.logger
    prev_level = logger.level
    logger.addHandler(capture)
    logger.setLevel(logging.INFO)
    try:
        with param2.Param2Client.from_env() as client:
            report, outputs = evaluate_hybrid_dataset(
                data,
                embed_fn=client.embed,
                thresholds=thresholds,
                execution_mode="live_measured",
                usage=None,
                dataset_sha256=sha,
            )
            report["usage"] = capture.summary()
    except (param2.Param2ConfigError, param2.Param2UpstreamError, OSError) as exc:
        print(f"Live hybrid evaluation failed: {exc}", file=sys.stderr)
        return 1
    finally:
        logger.removeHandler(capture)
        logger.setLevel(prev_level)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    if args.outputs_file:
        args.outputs_file.parent.mkdir(parents=True, exist_ok=True)
        args.outputs_file.write_text(
            json.dumps(outputs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Completed live hybrid evaluation on {len(outputs)} cases.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
