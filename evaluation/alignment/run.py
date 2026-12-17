"""Run with python -m evaluation.alignment.run from the repository root."""

import argparse
import hashlib
import json
import logging
import unicodedata
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Annotated

import numpy as np
from pydantic import BaseModel, Field, PositiveInt, StringConstraints, ValidationError, model_validator

from backend.app.semantic.alignment import AlignmentThresholds, assign_matches, cosine_matrix
from backend.app.semantic import param2

Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ClauseText = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
Clauses = Annotated[list[ClauseText], Field(min_length=1, max_length=30)]
LEXICAL_DEFAULTS = AlignmentThresholds(0.05, 0.20, 0.03)


class Case(BaseModel):
    case_id: Nonblank
    group_id: Nonblank
    source_clauses: Clauses
    target_clauses: Clauses
    matches: list[tuple[PositiveInt, PositiveInt]]

    @model_validator(mode="after")
    def check_matches(self):
        sources, targets = set(), set()
        for source, target in self.matches:
            if (
                source > len(self.source_clauses)
                or target > len(self.target_clauses)
                or source in sources
                or target in targets
            ):
                raise ValueError("Gold pairs must be in bounds and one-to-one.")
            sources.add(source)
            targets.add(target)
        return self


class Dataset(BaseModel):
    dataset_id: Nonblank
    held_out_description: Nonblank
    calibration_description: Nonblank
    calibration_group_ids: list[Nonblank]
    cases: Annotated[list[Case], Field(min_length=1)]

    @model_validator(mode="after")
    def check_split(self):
        if len({case.case_id for case in self.cases}) != len(self.cases):
            raise ValueError("Case IDs must be unique.")
        if {case.group_id for case in self.cases}.intersection(self.calibration_group_ids):
            raise ValueError("Calibration and held-out groups must be disjoint.")
        return self


def tokens(text: str) -> set[str]:
    # Include Unicode combining marks so Tamil vowel signs stay with their words.
    words = []
    for char in unicodedata.normalize("NFC", text.casefold()):
        words.append(char if char.isalnum() or unicodedata.category(char).startswith("M") else " ")
    return set("".join(words).split())


def lexical_scores(case: Case) -> np.ndarray:
    source = [tokens(text) for text in case.source_clauses]
    target = [tokens(text) for text in case.target_clauses]
    return np.asarray([
        [len(left & right) / max(1, len(left | right)) for right in target]
        for left in source
    ])


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def measure(
    cases: list[Case], score: Callable[[Case], np.ndarray], thresholds: AlignmentThresholds
) -> dict:
    tp = fp = fn = omissions = omission_hits = uncertain = 0
    started = perf_counter()
    for case in cases:
        rows = assign_matches(score(case), **asdict(thresholds))
        gold = set(case.matches)
        predicted = set()
        missing = set()
        for row in rows:
            if row.status == "matched":
                assert row.source_index is not None and row.target_index is not None
                predicted.add((row.source_index + 1, row.target_index + 1))
            elif row.status == "missing_target":
                assert row.source_index is not None
                missing.add(row.source_index + 1)
            elif row.status == "uncertain":
                uncertain += 1
        tp += len(predicted & gold)
        fp += len(predicted - gold)
        fn += len(gold - predicted)
        gold_omissions = set(range(1, len(case.source_clauses) + 1)) - {s for s, _ in gold}
        omissions += len(gold_omissions)
        omission_hits += len(gold_omissions & missing)

    return {
        "alignment_tp": tp,
        "alignment_fp": fp,
        "alignment_fn": fn,
        "alignment_precision": ratio(tp, tp + fp),
        "alignment_recall": ratio(tp, tp + fn),
        "alignment_f1": ratio(2 * tp, 2 * tp + fp + fn),
        "gold_source_omissions": omissions,
        "detected_source_omissions": omission_hits,
        "omission_recall": ratio(omission_hits, omissions),
        "uncertain_pairs": uncertain,
        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
    }


class UsageCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.batches = []

    def emit(self, record: logging.LogRecord) -> None:
        # The client attaches a sanitized usage dictionary to successful batch records.
        if isinstance(record.args, tuple) and record.args and isinstance(record.args[-1], dict):
            self.batches.append(record.args[-1])

    def summary(self) -> dict:
        return {
            "successful_batches": len(self.batches),
            **{
                key: sum(batch[key] for batch in self.batches)
                if self.batches and all(key in batch for batch in self.batches) else None
                for key in ("prompt_tokens", "total_tokens", "cost")
            },
        }


def measure_semantic(cases: list[Case], thresholds: AlignmentThresholds) -> tuple[dict, dict]:
    capture = UsageCapture()
    logger = param2.logger
    previous_level = logger.level
    logger.addHandler(capture)
    logger.setLevel(logging.INFO)
    try:
        with param2.Param2Client.from_env() as client:
            def score(case: Case) -> np.ndarray:
                embeddings = client.embed(case.source_clauses + case.target_clauses)
                split = len(case.source_clauses)
                return cosine_matrix(embeddings[:split], embeddings[split:])

            metrics = measure(cases, score, thresholds)
    finally:
        logger.removeHandler(capture)
        logger.setLevel(previous_level)
    return metrics, capture.summary()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="Send held-out clauses to Param 2.")
    for name, defaults in (
        ("lexical", LEXICAL_DEFAULTS), ("semantic", AlignmentThresholds())
    ):
        parser.add_argument(
            f"--{name}-thresholds", type=float, nargs=3,
            metavar=("CANDIDATE", "CONFIDENT", "MARGIN"),
            default=tuple(asdict(defaults).values()),
        )
    args = parser.parse_args()
    try:
        raw = args.dataset.read_bytes()
        dataset = Dataset.model_validate_json(raw)
        lexical_thresholds = AlignmentThresholds(*args.lexical_thresholds)
        semantic_thresholds = AlignmentThresholds(*args.semantic_thresholds)
    except (OSError, ValidationError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            locations = [str(e["loc"]) for e in exc.errors(include_input=False)]
            parser.error("Invalid held-out dataset at " + ", ".join(locations))
        parser.error(str(exc))
    if args.dataset.resolve() == args.output.resolve():
        parser.error("Dataset and output paths must differ.")

    semantic = {"thresholds": asdict(semantic_thresholds), "metrics": None, "usage": None}
    exit_code = 0
    if args.live:
        try:
            semantic["metrics"], semantic["usage"] = measure_semantic(dataset.cases, semantic_thresholds)
            semantic["status"] = "measured"
        except (param2.Param2ConfigError, param2.Param2UpstreamError, OSError):
            semantic["status"] = "provider_failed"
            exit_code = 1
    else:
        semantic["status"] = "live_not_enabled"
    result = {
        "dataset_id": dataset.dataset_id,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "sample_counts": {
            "cases": len(dataset.cases),
            "source_clauses": sum(len(case.source_clauses) for case in dataset.cases),
            "target_clauses": sum(len(case.target_clauses) for case in dataset.cases),
            "gold_pairs": sum(len(case.matches) for case in dataset.cases),
        },
        "held_out_description": dataset.held_out_description,
        "calibration_description": dataset.calibration_description,
        "calibration_group_ids": dataset.calibration_group_ids,
        "methods": {
            "lexical": {
                "status": "measured",
                "thresholds": asdict(lexical_thresholds),
                "metrics": measure(dataset.cases, lexical_scores, lexical_thresholds),
                "usage": None,
            },
            "semantic": semantic,
        },
        "limitations": [
            "Scores are micro-averaged over confident one-to-one matches.",
            "Omission recall counts only source-only predictions for gold-unmatched source clauses.",
            "Latency includes scoring and assignment. Semantic latency also includes provider calls.",
            "Provider usage covers successful batches with reported fields. Retry billing is unknown.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {args.output}. Semantic status is {semantic['status']}.")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
