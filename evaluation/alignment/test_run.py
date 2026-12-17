import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from backend.app.semantic.param2 import Param2Client, Param2UpstreamError
from evaluation.alignment.run import AlignmentThresholds, Case, Dataset, UsageCapture, main, measure, tokens


def test_alignment_metrics_separate_uncertainty_from_omission_credit():
    case = Case(
        case_id="example", group_id="test",
        source_clauses=["a", "b", "c", "d"], target_clauses=["a", "b", "c"],
        matches=[(1, 1), (2, 2)],
    )
    scores = np.asarray([[1, 0, 0], [0, .73, 0], [0, 0, 0], [0, 0, 1]])
    metrics = measure([case], lambda _: scores, AlignmentThresholds())
    assert (metrics["alignment_tp"], metrics["alignment_fp"], metrics["alignment_fn"]) == (1, 1, 1)
    assert metrics["alignment_precision"] == metrics["alignment_recall"] == metrics["alignment_f1"] == .5
    assert metrics["uncertain_pairs"] == 1
    assert metrics["gold_source_omissions"] == 2
    assert metrics["detected_source_omissions"] == 1
    assert metrics["omission_recall"] == .5


def test_tamil_tokenization_preserves_combining_marks():
    assert tokens("ரூ. ரூ 500") == {"ரூ", "500"}


def test_dataset_rejects_calibration_overlap():
    with pytest.raises(ValidationError, match="disjoint"):
        Dataset(
            dataset_id="test", held_out_description="test", calibration_description="test",
            calibration_group_ids=["same"],
            cases=[Case(case_id="one", group_id="same", source_clauses=["a"], target_clauses=["b"], matches=[])],
        )


def test_alignment_dataset_gold_labels_agree_with_clause_indexes():
    dataset_dir = Path(__file__).resolve().parents[2] / "datasets" / "alignment"
    calibration = Dataset.model_validate_json((dataset_dir / "calibration.json").read_bytes())
    raw_held_out = json.loads((dataset_dir / "held_out.json").read_bytes())
    held_out = Dataset.model_validate(raw_held_out)
    assert set(held_out.calibration_group_ids) == {case.group_id for case in calibration.cases}

    for case in raw_held_out["cases"]:
        matched_source = {source for source, _ in case["matches"]}
        matched_target = {target for _, target in case["matches"]}
        assert set(case["missing_source_clauses"]) == (
            set(range(1, len(case["source_clauses"]) + 1)) - matched_source
        ), case["case_id"]
        assert set(case["extra_target_clauses"]) == (
            set(range(1, len(case["target_clauses"]) + 1)) - matched_target
        ), case["case_id"]
        assert set(case.get("paraphrased_target_clauses", [])) <= matched_target, case["case_id"]


def test_usage_totals_require_each_successful_batch_to_report_the_field():
    capture = UsageCapture()
    capture.batches.extend([{"total_tokens": 4, "cost": 0.1}, {"total_tokens": 3}])
    assert capture.summary() == {
        "successful_batches": 2, "prompt_tokens": None, "total_tokens": 7, "cost": None,
    }


@pytest.mark.parametrize("live", [False, True])
def test_cli_leaves_unmeasured_semantic_fields_null(tmp_path, monkeypatch, live):
    dataset = tmp_path / "test.json"
    output = tmp_path / "results.json"
    dataset.write_text(json.dumps({
        "dataset_id": "test", "held_out_description": "unit test input",
        "calibration_description": "none", "calibration_group_ids": [],
        "cases": [{
            "case_id": "one", "group_id": "test", "source_clauses": ["a"],
            "target_clauses": ["a"], "matches": [[1, 1]],
        }],
    }), encoding="utf-8")
    calls = []

    def failed_provider(cls):
        calls.append("provider")
        raise Param2UpstreamError("test failure")

    monkeypatch.setattr(Param2Client, "from_env", classmethod(failed_provider))
    argv = ["run", "--dataset", str(dataset), "--output", str(output)]
    if live:
        argv.append("--live")
    monkeypatch.setattr("sys.argv", argv)
    assert main() == int(live)
    methods = json.loads(output.read_text(encoding="utf-8"))["methods"]
    assert methods["lexical"]["metrics"]["alignment_f1"] == 1
    assert methods["lexical"]["metrics"]["omission_recall"] is None
    assert methods["semantic"]["status"] == ("provider_failed" if live else "live_not_enabled")
    assert methods["semantic"]["metrics"] is None
    assert methods["semantic"]["usage"] is None
    assert calls == (["provider"] if live else [])
