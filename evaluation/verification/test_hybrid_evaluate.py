"""Offline unit tests for the end-to-end hybrid evaluation runner using mocked embeddings."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
for _path in (_REPO_ROOT, _BACKEND_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from app.semantic.alignment import AlignmentThresholds  # noqa: E402
from app.semantic.param2 import DIMENSION  # noqa: E402
from evaluation.verification import hybrid_evaluate  # noqa: E402


def _unit_vec(axis: int) -> np.ndarray:
    vec = np.zeros(DIMENSION, dtype=np.float64)
    vec[axis % DIMENSION] = 1.0
    return vec


def test_validate_hybrid_dataset_on_checked_in_splits() -> None:
    cal = json.loads((_REPO_ROOT / "datasets" / "alignment" / "calibration.json").read_text(encoding="utf-8"))
    held = json.loads((_REPO_ROOT / "datasets" / "alignment" / "held_out.json").read_text(encoding="utf-8"))
    assert hybrid_evaluate.validate_hybrid_dataset(cal)["total_cases"] == 6
    assert hybrid_evaluate.validate_hybrid_dataset(held)["total_cases"] == 6


def test_validate_hybrid_dataset_rejects_calibration_overlap() -> None:
    bad = {
        "dataset_id": "bad",
        "calibration_group_ids": ["g1"],
        "cases": [
            {
                "case_id": "c1",
                "group_id": "g1",
                "source_clauses": ["Fee is Rs. 500."],
                "target_clauses": ["கட்டணம் ரூ. 500."],
                "matches": [[1, 1]],
            }
        ],
    }
    with pytest.raises(ValueError, match="overlap"):
        hybrid_evaluate.validate_hybrid_dataset(bad)


def test_hybrid_runner_separates_alignment_and_verification_failures() -> None:
    # Two synthetic document cases:
    # 1) en->ta: exact alignment + detectable amount change (500->750) + unrepresented scope nuance
    #    ("Only owner-occupiers qualify" vs "Owner-occupiers and tenants qualify" -> verification miss)
    # 2) ta->en: deliberate alignment failure where a fact_change pair is left orthogonal (unmatched)
    dataset = {
        "dataset_id": "mock-hybrid-test",
        "split": "held-out",
        "calibration_group_ids": ["cal-only"],
        "provenance": {"source_language": "en", "target_language": "ta"},
        "cases": [
            {
                "case_id": "case-en-ta-mixed",
                "group_id": "grp-1",
                "source_clauses": [
                    "The fee is INR 500.",
                    "Only owner-occupiers qualify for the rebate.",
                    "Bring an identity card.",
                ],
                "target_clauses": [
                    "தங்கள் சொந்த வீட்டில் வசிப்பவர்களும் வாடகைக்குக் குடியிருப்பவர்களும் தகுதியுடையவர்கள்.",
                    "கட்டணம் ரூ. 750.",
                    "குடிநீர் வசதி உள்ளது.",
                ],
                "matches": [[1, 2], [2, 1]],
                "missing_source_clauses": [3],
                "extra_target_clauses": [3],
                "fact_changes": [
                    {"source": 1, "target": 2, "type": "amount"},
                    {"source": 2, "target": 1, "type": "eligibility"},
                ],
            },
            {
                "case_id": "case-ta-en-align-fail",
                "group_id": "grp-2",
                "source_language": "ta",
                "target_language": "en",
                "source_clauses": ["கடைசி தேதி ஜனவரி 31, 2027."],
                "target_clauses": ["The deadline is February 15, 2027."],
                "matches": [[1, 1]],
                "missing_source_clauses": [],
                "extra_target_clauses": [],
                "fact_changes": [{"source": 1, "target": 1, "type": "date"}],
            },
        ],
    }

    def mock_embed(texts: list[str]) -> np.ndarray:
        if len(texts) == 6:
            # Case 1: s1<->t2 (axis 0), s2<->t1 (axis 1), s3 (axis 2), t3 (axis 3)
            vecs = [
                _unit_vec(0),
                _unit_vec(1),
                _unit_vec(2),
                _unit_vec(1),
                _unit_vec(0),
                _unit_vec(3),
            ]
        else:
            # Case 2: orthogonal vectors -> alignment fails to pair s1 & t1
            vecs = [_unit_vec(0), _unit_vec(1)]
        return np.stack(vecs)

    report, outputs = hybrid_evaluate.evaluate_hybrid_dataset(
        dataset,
        embed_fn=mock_embed,
        thresholds=AlignmentThresholds(0.65, 0.80, 0.03),
        execution_mode="offline_mock_test",
    )

    assert report["status"] == "offline_mock_test"
    assert report["alignment_metrics"]["tp"] == 2
    assert report["alignment_metrics"]["fn"] == 1
    assert report["alignment_metrics"]["omission_recall"] == 1.0
    assert report["alignment_metrics"]["extra_target_recall"] == 1.0

    # Amount mismatch detected (TP=1); eligibility scope missed on aligned pair (verification FN=1);
    # date mismatch missed due to alignment failure (alignment FN=1)
    assert report["verification_metrics"]["discrepancy"]["tp"] == 1
    assert report["verification_metrics"]["discrepancy"]["fn"] == 2
    assert report["verification_metrics"]["per_type_metrics"]["MISSING_CLAUSE"]["tp"] == 1
    assert report["verification_metrics"]["per_type_metrics"]["EXTRA_CLAUSE"]["tp"] == 1

    assert sorted(report["direction_metrics"].keys()) == ["en->ta", "ta->en"]
    assert report["alignment_metrics"]["segmentation_mismatch_cases"] == 0
    assert report["failure_decomposition"]["verification_failure_count"] == 1
    assert report["failure_decomposition"]["alignment_failure_count"] == 2  # missed_alignment + missed_discrepancy_due_to_alignment
    assert len(outputs) == 2


def test_hybrid_runner_penalizes_spurious_review_on_exact_case_accuracy() -> None:
    dataset = {
        "dataset_id": "spurious-review-test",
        "split": "held-out",
        "calibration_group_ids": [],
        "provenance": {"source_language": "en", "target_language": "ta"},
        "cases": [
            {
                "case_id": "equiv-but-uncertain",
                "group_id": "g-unc",
                "source_clauses": ["Library membership is free for residents."],
                "target_clauses": ["குடியிருப்பாளர்களுக்கு நூலக உறுப்பினர் சேர்க்கை இலவசம்."],
                "matches": [[1, 1]],
                "missing_source_clauses": [],
                "extra_target_clauses": [],
                "fact_changes": [],
            }
        ],
    }

    def uncertain_embed(_texts: list[str]) -> np.ndarray:
        # Cosine 0.72 -> candidate (>=0.65) but < confident (0.80) -> uncertain / REVIEW_REQUIRED
        v0 = _unit_vec(0)
        v1 = np.zeros(DIMENSION, dtype=np.float64)
        v1[0] = 0.72
        v1[1] = float(np.sqrt(1.0 - 0.72**2))
        return np.stack([v0, v1])

    report, outputs = hybrid_evaluate.evaluate_hybrid_dataset(
        dataset,
        embed_fn=uncertain_embed,
        execution_mode="offline_mock_test",
    )
    assert report["verification_metrics"]["review_required_outcomes"]["non_ambiguous_review_count"] == 1
    assert report["verification_metrics"]["exact_case_finding_set_accuracy"] == 0.0
    assert outputs[0]["exact_finding_set_match"] is False


def test_hybrid_cli_dry_run_never_calls_api_or_fabricates_metrics(tmp_path: Path) -> None:
    out_file = tmp_path / "dry.json"
    code = hybrid_evaluate.main(
        [
            "--dataset",
            str(_REPO_ROOT / "datasets" / "alignment" / "held_out.json"),
            "--output",
            str(out_file),
        ]
    )
    assert code == 0
    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert saved["status"] == "live_not_enabled"
    assert saved["sample_counts"]["total_cases"] == 6
