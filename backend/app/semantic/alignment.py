from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import linear_sum_assignment

from .vectors import normalize_rows

DEFAULT_CANDIDATE_THRESHOLD = 0.65
DEFAULT_CONFIDENT_THRESHOLD = 0.80
DEFAULT_AMBIGUITY_MARGIN = 0.03


@dataclass(frozen=True)
class AlignmentThresholds:
    candidate_threshold: float = DEFAULT_CANDIDATE_THRESHOLD
    confident_threshold: float = DEFAULT_CONFIDENT_THRESHOLD
    ambiguity_margin: float = DEFAULT_AMBIGUITY_MARGIN

    def __post_init__(self) -> None:
        if not -1 <= self.candidate_threshold <= self.confident_threshold <= 1:
            raise ValueError("Thresholds must satisfy -1 <= candidate <= confident <= 1.")
        if not 0 <= self.ambiguity_margin <= 2:
            raise ValueError("Ambiguity margin must be between 0 and 2.")


@dataclass(frozen=True)
class Alignment:
    source_index: int | None
    target_index: int | None
    similarity: float | None
    status: Literal["matched", "uncertain", "missing_target", "extra_target"]


def cosine_matrix(source: ArrayLike, target: ArrayLike) -> NDArray[np.float64]:
    """Return cosine scores in source-row, target-column order."""
    source_vectors = np.asarray(source, dtype=np.float64)
    target_vectors = np.asarray(target, dtype=np.float64)
    if (
        source_vectors.ndim != 2
        or target_vectors.ndim != 2
        or source_vectors.shape[1] != target_vectors.shape[1]
        or source_vectors.shape[1] == 0
    ):
        raise ValueError("Source and target must be matrices with the same vector dimension.")
    scores = normalize_rows(source_vectors) @ normalize_rows(target_vectors).T
    return np.clip(scores, -1.0, 1.0)


def assign_matches(
    similarities: ArrayLike,
    *,
    candidate_threshold: float = DEFAULT_CANDIDATE_THRESHOLD,
    confident_threshold: float = DEFAULT_CONFIDENT_THRESHOLD,
    ambiguity_margin: float = DEFAULT_AMBIGUITY_MARGIN,
) -> list[Alignment]:
    """Return one row per source in order, then remaining targets in order."""
    AlignmentThresholds(candidate_threshold, confident_threshold, ambiguity_margin)

    scores = np.asarray(similarities, dtype=np.float64)
    if scores.ndim != 2 or not np.all((scores >= -1) & (scores <= 1)):
        raise ValueError("Expected a matrix of finite cosine scores in [-1, 1].")
    source_count, target_count = scores.shape

    # The extra columns let each source go unmatched. The extra rows do the
    # same for each target. Remaining dummy rows and columns pair at zero cost.
    size = source_count + target_count
    weights = np.full((size, size), -np.inf)
    candidates = scores >= candidate_threshold
    weights[:source_count, :target_count] = np.where(
        candidates, scores - candidate_threshold, -np.inf
    )
    source_indices = np.arange(source_count)
    target_indices = np.arange(target_count)
    weights[source_indices, target_count + source_indices] = 0
    weights[source_count + target_indices, target_indices] = 0
    weights[source_count:, target_count:] = 0

    rows, columns = linear_sum_assignment(weights, maximize=True)
    # A pair at the gate adds zero weight. Resolve that tie as two unmatched rows.
    pairs = {
        int(row): int(column)
        for row, column in zip(rows, columns, strict=True)
        if row < source_count and column < target_count and weights[row, column] > 0
    }

    # Compare the assigned score with eligible alternatives on both sides,
    # including alternatives assigned to a different row by the optimizer.
    candidate_scores = np.where(candidates, scores, -np.inf)
    alignments = []
    for row in range(source_count):
        column = pairs.get(row)
        if column is None:
            alignments.append(Alignment(row, None, None, "missing_target"))
            continue
        score = float(scores[row, column])
        alternative_cutoff = np.nextafter(score - ambiguity_margin, -np.inf)
        source_alternative = candidate_scores[row, :] >= alternative_cutoff
        target_alternative = candidate_scores[:, column] >= alternative_cutoff
        source_alternative[column] = False
        target_alternative[row] = False
        uncertain = (
            score < confident_threshold or source_alternative.any() or target_alternative.any()
        )
        alignments.append(Alignment(row, column, score, "uncertain" if uncertain else "matched"))

    used_targets = set(pairs.values())
    alignments.extend(
        Alignment(None, column, None, "extra_target")
        for column in range(target_count)
        if column not in used_targets
    )
    return alignments
