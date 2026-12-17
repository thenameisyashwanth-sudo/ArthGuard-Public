"""Public ArthGuard V2 deterministic verification & rights boundary module.

Exports exact signatures required by docs/API_CONTRACT.md Section 6:
- verify_pair(source_text, target_text, source_language, target_language) -> list[dict]
- classify_rights(source_text, target_text, finding_type, document_type) -> str | None
"""

from __future__ import annotations

from .amounts import compare_amounts, extract_amounts
from .dates import compare_dates, extract_dates
from .eligibility import compare_eligibility
from .normalize import normalize_text_for_matching
from .numbers import compare_numbers, extract_numbers
from .rights import classify_rights

VALID_FINDING_TYPES: frozenset[str] = frozenset(
    {
        "AMOUNT_MISMATCH",
        "DATE_MISMATCH",
        "NUMBER_MISMATCH",
        "ELIGIBILITY_MISMATCH",
        "MISSING_CLAUSE",
        "EXTRA_CLAUSE",
        "REVIEW_REQUIRED",
    }
)

VALID_SEVERITIES: frozenset[str] = frozenset({"high", "medium", "info"})


def _deduplicate_findings(findings: list[dict]) -> list[dict]:
    """Preserve stable deterministic finding order while removing exact duplicates."""
    seen: set[tuple[str, str, str | None, str | None, str]] = set()
    unique: list[dict] = []
    for item in findings:
        key = (
            item["type"],
            item["severity"],
            item["source_value"],
            item["target_value"],
            item["explanation"],
        )
        if key not in seen:
            seen.add(key)
            unique.append(
                {
                    "type": item["type"],
                    "severity": item["severity"],
                    "source_value": item["source_value"],
                    "target_value": item["target_value"],
                    "explanation": item["explanation"],
                    "rights_impact": None,
                }
            )
    return unique


def verify_pair(
    source_text: str,
    target_text: str,
    source_language: str,
    target_language: str,
) -> list[dict]:
    """Compare a matched English/Tamil clause pair deterministically.

    Returns findings matching API_CONTRACT.md with rights_impact initially None.
    """
    src_norm = normalize_text_for_matching(source_text)
    tgt_norm = normalize_text_for_matching(target_text)

    if not src_norm or not tgt_norm:
        return []

    findings: list[dict] = []

    # 1. Financial amounts
    src_amounts = extract_amounts(src_norm)
    tgt_amounts = extract_amounts(tgt_norm)
    findings.extend(compare_amounts(src_amounts, tgt_amounts))

    # 2. Dates & deadlines
    src_dates = extract_dates(src_norm)
    tgt_dates = extract_dates(tgt_norm)
    findings.extend(compare_dates(src_dates, tgt_dates))

    # 3. General numbers (explicitly excluding currency & date spans to avoid duplicates)
    src_excluded = [(a.start, a.end) for a in src_amounts] + [
        (d.start, d.end) for d in src_dates
    ]
    tgt_excluded = [(a.start, a.end) for a in tgt_amounts] + [
        (d.start, d.end) for d in tgt_dates
    ]
    src_numbers = extract_numbers(src_norm, src_excluded)
    tgt_numbers = extract_numbers(tgt_norm, tgt_excluded)
    findings.extend(compare_numbers(src_numbers, tgt_numbers))

    # 4. Eligibility & negation polarity
    findings.extend(
        compare_eligibility(src_norm, tgt_norm, source_language, target_language)
    )

    return _deduplicate_findings(findings)


__all__ = [
    "verify_pair",
    "classify_rights",
    "VALID_FINDING_TYPES",
    "VALID_SEVERITIES",
]
