from typing import Literal

from pydantic import BaseModel

Language = Literal["en", "ta"]
DocumentType = Literal["government", "wikipedia", "general"]
AlignmentStatus = Literal["matched", "uncertain", "missing_target", "extra_target"]
FindingType = Literal[
    "AMOUNT_MISMATCH",
    "DATE_MISMATCH",
    "NUMBER_MISMATCH",
    "ELIGIBILITY_MISMATCH",
    "MISSING_CLAUSE",
    "EXTRA_CLAUSE",
    "REVIEW_REQUIRED",
]
RightsImpact = Literal["BENEFIT", "OPPORTUNITY", "ELIGIBILITY", "OBLIGATION_SAFETY"]


class Provenance(BaseModel):
    source_title: str | None = None
    target_title: str | None = None
    source_url: str | None = None
    target_url: str | None = None
    source_revision: str | None = None
    target_revision: str | None = None


class AuditRequest(Provenance):
    source_text: str
    target_text: str
    source_language: Language
    target_language: Language
    document_type: DocumentType = "government"


class Clause(BaseModel):
    id: str
    text: str
    section: str | None


class Finding(BaseModel):
    type: FindingType
    severity: Literal["high", "medium", "info"]
    source_value: str | None
    target_value: str | None
    explanation: str
    rights_impact: RightsImpact | None


class AuditAlignment(BaseModel):
    source_id: str | None
    target_id: str | None
    source_text: str | None
    target_text: str | None
    similarity: float | None
    status: AlignmentStatus
    findings: list[Finding]


class SectionCoverage(BaseModel):
    section: str
    source_total: int
    matched_count: int
    reference_pct: float | None


class Coverage(BaseModel):
    matched_count: int
    uncertain_count: int
    missing_source_counterpart_count: int
    extra_target_count: int
    source_total: int
    target_total: int
    reference_pct: float | None
    target_pct: float | None
    sections: list[SectionCoverage]


class AuditResponse(Provenance):
    document_type: DocumentType
    source_language: Language
    target_language: Language
    source_clauses: list[Clause]
    target_clauses: list[Clause]
    similarity_matrix: list[list[float]]
    alignments: list[AuditAlignment]
    coverage: Coverage
    warnings: list[str]


class ExtractResponse(BaseModel):
    text: str
    warnings: list[str]
