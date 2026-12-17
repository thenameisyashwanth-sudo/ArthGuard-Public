from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .alignment import AlignmentThresholds, assign_matches, cosine_matrix
from .models import (
    AlignmentStatus,
    AuditAlignment,
    AuditRequest,
    AuditResponse,
    Clause,
    Coverage,
    Finding,
    Provenance,
    SectionCoverage,
)
from .param2 import DIMENSION, Param2UpstreamError


@dataclass(frozen=True)
class Verifier:
    verify_pair: Callable[[str, str, str, str], list[dict]]
    classify_rights: Callable[[str | None, str | None, str, str], str | None]


def build_audit(
    request: AuditRequest,
    source_clauses: list[Clause],
    target_clauses: list[Clause],
    vectors: NDArray[np.float64],
    thresholds: AlignmentThresholds,
    verifier: Verifier,
) -> AuditResponse:
    source_count = len(source_clauses)
    if vectors.shape != (source_count + len(target_clauses), DIMENSION):
        raise Param2UpstreamError("Param 2 returned an invalid embedding batch.")
    try:
        matrix = cosine_matrix(vectors[:source_count], vectors[source_count:])
    except ValueError:
        raise Param2UpstreamError("Param 2 returned an invalid embedding batch.") from None
    matches = assign_matches(
        matrix,
        candidate_threshold=thresholds.candidate_threshold,
        confident_threshold=thresholds.confident_threshold,
        ambiguity_margin=thresholds.ambiguity_margin,
    )

    alignments = []
    for match in matches:
        source = source_clauses[match.source_index] if match.source_index is not None else None
        target = target_clauses[match.target_index] if match.target_index is not None else None
        alignments.append(
            AuditAlignment(
                source_id=source.id if source else None,
                target_id=target.id if target else None,
                source_text=source.text if source else None,
                target_text=target.text if target else None,
                similarity=match.similarity,
                status=match.status,
                findings=_findings(request, match.status, source, target, verifier),
            )
        )

    coverage = _coverage(source_clauses, len(target_clauses), alignments)
    warnings = []
    if coverage.matched_count != max(coverage.source_total, coverage.target_total):
        warnings.append(
            "Review uncertain and unmatched clauses in context. Split or merged clauses can "
            "affect one-to-one alignment."
        )
    return AuditResponse(
        **request.model_dump(include=set(Provenance.model_fields)),
        document_type=request.document_type,
        source_language=request.source_language,
        target_language=request.target_language,
        source_clauses=source_clauses,
        target_clauses=target_clauses,
        similarity_matrix=matrix.tolist(),
        alignments=alignments,
        coverage=coverage,
        warnings=warnings,
    )


def _findings(
    request: AuditRequest,
    status: AlignmentStatus,
    source: Clause | None,
    target: Clause | None,
    verifier: Verifier,
) -> list[Finding]:
    source_text = source.text if source else None
    target_text = target.text if target else None
    if status == "matched":
        assert source_text is not None and target_text is not None
        proposed = verifier.verify_pair(
            source_text, target_text, request.source_language, request.target_language
        )
    else:
        if status == "uncertain":
            kind = "REVIEW_REQUIRED"
            severity = "info"
            explanation = "Review both clauses. The alignment is ambiguous or has low confidence."
        elif status == "missing_target":
            kind = "MISSING_CLAUSE"
            severity = "medium"
            if request.document_type == "wikipedia":
                explanation = "Review both extracts for a potential knowledge coverage gap."
            else:
                explanation = "No confident counterpart found. Review the complete versions."
        else:
            kind = "EXTRA_CLAUSE"
            severity = "info"
            if request.document_type == "wikipedia":
                explanation = "The target extract may cover knowledge beyond the reference extract."
            else:
                explanation = "This target clause has no confidently aligned reference clause."
        proposed = [
            {
                "type": kind,
                "severity": severity,
                "source_value": None,
                "target_value": None,
                "explanation": explanation,
            }
        ]

    findings = []
    for finding in proposed:
        reported = {**finding, "rights_impact": None}
        if finding["type"] != "REVIEW_REQUIRED":
            impact = verifier.classify_rights(
                source_text, target_text, finding["type"], request.document_type
            )
            if request.document_type == "government":
                reported["rights_impact"] = impact
        if request.document_type != "government" and finding["severity"] == "high":
            reported["severity"] = "medium"
        findings.append(Finding.model_validate(reported))
    return findings


def _coverage(
    source: list[Clause], target_count: int, alignments: list[AuditAlignment]
) -> Coverage:
    counts = Counter(row.status for row in alignments)
    matched_ids = {row.source_id for row in alignments if row.status == "matched"}
    section_totals = Counter(clause.section for clause in source if clause.section is not None)
    section_matches = Counter(
        clause.section for clause in source if clause.id in matched_ids and clause.section is not None
    )
    matched = counts["matched"]
    return Coverage(
        matched_count=matched,
        uncertain_count=counts["uncertain"],
        missing_source_counterpart_count=counts["missing_target"],
        extra_target_count=counts["extra_target"],
        source_total=len(source),
        target_total=target_count,
        reference_pct=_percent(matched, len(source)),
        target_pct=_percent(matched, target_count),
        sections=[
            SectionCoverage(
                section=section,
                source_total=total,
                matched_count=section_matches[section],
                reference_pct=_percent(section_matches[section], total),
            )
            for section, total in section_totals.items()
        ],
    )


def _percent(matched: int, total: int) -> float | None:
    return round(100 * matched / total, 1) if total else None
