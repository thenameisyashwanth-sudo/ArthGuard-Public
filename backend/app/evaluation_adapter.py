"""Adapters converting measured evaluation artifacts into ArthLab's EvaluationBundle schema."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    val = float(value)
    return val if math.isfinite(val) else None


def _int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def adapt_alignment_artifact(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert evaluation/alignment/results.json to EvaluationResultArtifact when measured."""
    if not isinstance(data, dict):
        return None
    dataset_id = data.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        return None
    if data.get("status") == "awaiting_held_out_labels" or data.get("split") == "calibration":
        return None
    if "calibration" in dataset_id.lower() and "held" not in dataset_id.lower():
        return None

    methods_raw = data.get("methods")
    if isinstance(methods_raw, list):
        if data.get("status") != "measured" or not methods_raw:
            return None
        return {**data, "task": "alignment"}

    if not isinstance(methods_raw, dict):
        return None

    semantic_raw = methods_raw.get("semantic")
    lexical_raw = methods_raw.get("lexical")
    if not isinstance(semantic_raw, dict) or semantic_raw.get("status") != "measured":
        return None
    semantic_metrics = semantic_raw.get("metrics")
    if not isinstance(semantic_metrics, dict):
        return None

    adapted_methods: list[dict[str, Any]] = []
    if isinstance(lexical_raw, dict) and lexical_raw.get("status") == "measured":
        lex_m = lexical_raw.get("metrics")
        if isinstance(lex_m, dict):
            adapted_methods.append(
                {
                    "method": "lexical",
                    "label": "Lexical Overlap Alignment",
                    "precision": _finite_number(lex_m.get("alignment_precision")),
                    "recall": _finite_number(lex_m.get("alignment_recall")),
                    "f1": _finite_number(lex_m.get("alignment_f1")),
                    "omission_recall": _finite_number(lex_m.get("omission_recall")),
                    "tp": _int_or_none(lex_m.get("alignment_tp")),
                    "fp": _int_or_none(lex_m.get("alignment_fp")),
                    "fn": _int_or_none(lex_m.get("alignment_fn")),
                    "latency_ms": _finite_number(lex_m.get("elapsed_ms")),
                    "tokens_used": None,
                    "notes": f"Thresholds: {lexical_raw.get('thresholds')}",
                }
            )

    sem_usage = semantic_raw.get("usage") if isinstance(semantic_raw.get("usage"), dict) else {}
    adapted_methods.append(
        {
            "method": "embedding_only",
            "label": "Param 2 Semantic Alignment",
            "precision": _finite_number(semantic_metrics.get("alignment_precision")),
            "recall": _finite_number(semantic_metrics.get("alignment_recall")),
            "f1": _finite_number(semantic_metrics.get("alignment_f1")),
            "omission_recall": _finite_number(semantic_metrics.get("omission_recall")),
            "tp": _int_or_none(semantic_metrics.get("alignment_tp")),
            "fp": _int_or_none(semantic_metrics.get("alignment_fp")),
            "fn": _int_or_none(semantic_metrics.get("alignment_fn")),
            "latency_ms": _finite_number(semantic_metrics.get("elapsed_ms")),
            "tokens_used": _int_or_none(sem_usage.get("total_tokens")),
            "notes": f"Thresholds: {semantic_raw.get('thresholds')}",
        }
    )

    counts_raw = data.get("sample_counts") if isinstance(data.get("sample_counts"), dict) else {}
    cases_count = _int_or_none(counts_raw.get("cases")) or 0
    if cases_count <= 0:
        return None

    limitations = [
        str(item) for item in (data.get("limitations") or []) if isinstance(item, str)
    ]
    limitations.append(
        "Alignment metrics evaluate clause matching and omission recall only; factual verification is reported separately."
    )

    return {
        "task": "alignment",
        "dataset_id": dataset_id,
        "sample_counts": {
            "total_cases": cases_count,
            "held_out_cases": cases_count,
        },
        "calibration_description": data.get("calibration_description"),
        "held_out_description": data.get("held_out_description"),
        "methods": adapted_methods,
        "limitations": limitations,
    }


def adapt_hybrid_artifact(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert measured document-level hybrid results to EvaluationResultArtifact."""
    if not isinstance(data, dict):
        return None
    status = data.get("status")
    dataset_id = data.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        return None

    if status == "measured":
        methods = data.get("methods")
        if not isinstance(methods, list) or not methods:
            return None
        return {**data, "task": "verification"}

    if status != "live_measured" or data.get("evaluation_scope") != "document_level_end_to_end_hybrid":
        return None
    if data.get("split") == "calibration":
        return None

    counts_raw = data.get("sample_counts") if isinstance(data.get("sample_counts"), dict) else {}
    total_cases = _int_or_none(counts_raw.get("total_cases")) or 0
    held_out_cases = _int_or_none(counts_raw.get("held_out_cases")) or 0
    if total_cases <= 0 or held_out_cases <= 0:
        return None

    ver_raw = data.get("verification_metrics") if isinstance(data.get("verification_metrics"), dict) else {}
    disc = ver_raw.get("discrepancy") if isinstance(ver_raw.get("discrepancy"), dict) else {}
    case_bin = (
        ver_raw.get("case_binary_discrepancy")
        if isinstance(ver_raw.get("case_binary_discrepancy"), dict)
        else {}
    )
    align_raw = data.get("alignment_metrics") if isinstance(data.get("alignment_metrics"), dict) else {}
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}

    per_type_raw = ver_raw.get("per_type_metrics") if isinstance(ver_raw.get("per_type_metrics"), dict) else {}
    per_type_counts: dict[str, int] = {}
    for ftype, stats in per_type_raw.items():
        if isinstance(stats, dict):
            tp = _int_or_none(stats.get("tp")) or 0
            fn = _int_or_none(stats.get("fn")) or 0
            per_type_counts[str(ftype)] = tp + fn

    limitations = [
        str(item) for item in (data.get("limitations") or []) if isinstance(item, str)
    ]
    origin_metrics = data.get("origin_metrics")
    origin_note = ""
    if isinstance(origin_metrics, dict) and origin_metrics:
        parts = []
        for okey, ostat in sorted(origin_metrics.items()):
            if isinstance(ostat, dict):
                af1 = (ostat.get("alignment") or {}).get("f1")
                df1 = (ostat.get("discrepancy") or {}).get("f1")
                parts.append(f"{okey} (n={ostat.get('cases')}): align F1={af1}, discrepancy F1={df1}")
        if parts:
            origin_note = " Breakdown — " + "; ".join(parts) + "."

    return {
        "task": "verification",
        "dataset_id": f"{dataset_id} (document-level hybrid)",
        "sample_counts": {
            "total_cases": total_cases,
            "calibration_cases": _int_or_none(counts_raw.get("calibration_cases")) or 0,
            "held_out_cases": _int_or_none(counts_raw.get("held_out_cases")) or 0,
            "ambiguous_cases": _int_or_none(counts_raw.get("ambiguous_pairs")) or 0,
        },
        "held_out_description": (
            f"End-to-end document hybrid run on split '{data.get('split', 'held-out')}' "
            f"using model {data.get('model', 'param2-embedding')}."
            f"{origin_note}"
        ),
        "methods": [
            {
                "method": "hybrid",
                "label": "End-to-End Hybrid (Param 2 Alignment + Rules)",
                "precision": _finite_number(disc.get("precision")),
                "recall": _finite_number(disc.get("recall")),
                "f1": _finite_number(disc.get("f1")),
                "omission_recall": _finite_number(align_raw.get("omission_recall")),
                "false_flag_rate": _finite_number(case_bin.get("no_discrepancy_false_positive_rate")),
                "tp": _int_or_none(disc.get("tp")),
                "fp": _int_or_none(disc.get("fp")),
                "fn": _int_or_none(disc.get("fn")),
                "latency_ms": _finite_number(data.get("elapsed_ms")),
                "tokens_used": _int_or_none(usage.get("total_tokens")),
                "notes": (
                    f"Alignment F1={align_raw.get('f1')}; "
                    f"exact case accuracy={ver_raw.get('exact_case_finding_set_accuracy')}."
                ),
            }
        ],
        "per_type_counts": per_type_counts,
        "limitations": limitations,
        "measured_at": data.get("measured_at"),
    }


def load_evaluation_bundle(repo_root: Path) -> dict[str, Any]:
    """Load measured alignment and document-level hybrid verification results if available."""
    alignment = adapt_alignment_artifact(
        _read_json_dict(repo_root / "evaluation" / "alignment" / "results.json")
    )
    hybrid = adapt_hybrid_artifact(
        _read_json_dict(repo_root / "evaluation" / "verification" / "hybrid_held_out_results.json")
    )
    if hybrid is None:
        hybrid = adapt_hybrid_artifact(
            _read_json_dict(repo_root / "evaluation" / "verification" / "results.json")
        )
    return {"alignment": alignment, "verification": hybrid}
