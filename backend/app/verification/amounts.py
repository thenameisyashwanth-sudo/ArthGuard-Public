"""Deterministic financial amount extraction and comparison (English & Tamil)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .normalize import format_canonical_number, parse_numeric_token, spans_overlap

_MULTIPLIER_MAP: dict[str, float] = {
    "thousand": 1_000.0,
    "ஆயிரம்": 1_000.0,
    "lakh": 100_000.0,
    "lakhs": 100_000.0,
    "lac": 100_000.0,
    "lacs": 100_000.0,
    "லட்சம்": 100_000.0,
    "இலட்சம்": 100_000.0,
    "crore": 10_000_000.0,
    "crores": 10_000_000.0,
    "கோடி": 10_000_000.0,
}

_CURRENCY_PREFIX_MAP: dict[str, str] = {
    "₹": "INR",
    "rs": "INR",
    "rs.": "INR",
    "inr": "INR",
    "ரூ": "INR",
    "ரூ.": "INR",
    "ரூபாய்": "INR",
    "$": "USD",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
}

_CURRENCY_SUFFIX_MAP: dict[str, str] = {
    "rupee": "INR",
    "rupees": "INR",
    "inr": "INR",
    "rs": "INR",
    "rs.": "INR",
    "ரூபாய்": "INR",
    "ரூ": "INR",
    "ரூ.": "INR",
    "dollar": "USD",
    "dollars": "USD",
    "usd": "USD",
    "euro": "EUR",
    "euros": "EUR",
    "eur": "EUR",
    "pound": "GBP",
    "pounds": "GBP",
    "gbp": "GBP",
}

_NUM_PATTERN = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_MULT_PATTERN = (
    r"(?:thousands?|lakhs?|lacs?|crores?|ஆயிரம்|லட்சம்|இலட்சம்|கோடி)"
)
_PREFIX_CUR_PATTERN = r"(?:₹|Rs\.?|INR|ரூபாய்|ரூ\.?|USD|\$|EUR|€|GBP|£)"
_SUFFIX_CUR_PATTERN = (
    r"(?:rupees?|INR|Rs\.?|ரூபாய்|ரூ\.?|dollars?|USD|euros?|EUR|pounds?|GBP)"
)

_PREFIX_AMOUNT_RE = re.compile(
    rf"(?P<prefix>{_PREFIX_CUR_PATTERN})\s*"
    rf"(?P<num>{_NUM_PATTERN})(?:/-)?"
    rf"(?:\s*(?P<mult>{_MULT_PATTERN}))?"
    rf"(?:\s*(?P<suffix>{_SUFFIX_CUR_PATTERN}))?",
    re.IGNORECASE,
)

_SUFFIX_AMOUNT_RE = re.compile(
    rf"(?<![0-9.,])(?P<num>{_NUM_PATTERN})(?:/-)?"
    rf"(?:\s*(?P<mult>{_MULT_PATTERN}))?"
    rf"\s*(?P<suffix>{_SUFFIX_CUR_PATTERN})"
    rf"(?![A-Za-z0-9_])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AmountMention:
    raw: str
    value: float
    currency: str
    start: int
    end: int

    def canonical_label(self) -> str:
        return f"{format_canonical_number(self.value)} {self.currency}"


def _resolve_multiplier(mult: str | None) -> float | None:
    if not mult:
        return 1.0
    key = mult.strip().lower()
    if key == "thousands":
        key = "thousand"
    return _MULTIPLIER_MAP.get(key)


def _normalize_currency(token: str) -> str | None:
    key = token.strip().lower()
    return _CURRENCY_PREFIX_MAP.get(key) or _CURRENCY_SUFFIX_MAP.get(key)


def extract_amounts(norm_text: str) -> list[AmountMention]:
    """Extract unambiguous currency amount expressions from normalized text."""
    candidates: list[AmountMention] = []

    for match in _PREFIX_AMOUNT_RE.finditer(norm_text):
        # Ensure word-like currency abbreviations (Rs, INR, USD) aren't inside words
        prefix = match.group("prefix")
        if prefix[0].isalpha() and match.start() > 0 and norm_text[match.start() - 1].isalnum():
            continue

        num_val = parse_numeric_token(match.group("num"))
        mult_val = _resolve_multiplier(match.group("mult"))
        cur = _normalize_currency(prefix)
        suffix = match.group("suffix")
        if suffix:
            suf_cur = _normalize_currency(suffix)
            if suf_cur and cur and suf_cur != cur:
                continue
        if num_val is None or mult_val is None or cur is None:
            continue

        candidates.append(
            AmountMention(
                raw=match.group(0).strip(),
                value=num_val * mult_val,
                currency=cur,
                start=match.start(),
                end=match.end(),
            )
        )

    for match in _SUFFIX_AMOUNT_RE.finditer(norm_text):
        span = (match.start(), match.end())
        if any(spans_overlap(span, (c.start, c.end)) for c in candidates):
            continue

        num_val = parse_numeric_token(match.group("num"))
        mult_val = _resolve_multiplier(match.group("mult"))
        cur = _normalize_currency(match.group("suffix"))
        if num_val is None or mult_val is None or cur is None:
            continue

        candidates.append(
            AmountMention(
                raw=match.group(0).strip(),
                value=num_val * mult_val,
                currency=cur,
                start=match.start(),
                end=match.end(),
            )
        )

    candidates.sort(key=lambda item: item.start)
    return candidates


def compare_amounts(
    source_amounts: list[AmountMention],
    target_amounts: list[AmountMention],
) -> list[dict]:
    """Compare extracted financial amounts conservatively."""
    if not source_amounts and not target_amounts:
        return []

    if len(source_amounts) == 1 and len(target_amounts) == 1:
        src = source_amounts[0]
        tgt = target_amounts[0]
        if src.currency != tgt.currency:
            return [
                {
                    "type": "REVIEW_REQUIRED",
                    "severity": "info",
                    "source_value": src.canonical_label(),
                    "target_value": tgt.canonical_label(),
                    "explanation": (
                        f"Different currency units detected ({src.currency} vs {tgt.currency}); "
                        "cannot convert deterministically without verified exchange terms."
                    ),
                    "rights_impact": None,
                }
            ]

        if abs(src.value - tgt.value) <= 1e-6:
            return []

        return [
            {
                "type": "AMOUNT_MISMATCH",
                "severity": "high",
                "source_value": src.canonical_label(),
                "target_value": tgt.canonical_label(),
                "explanation": (
                    f"Comparable financial amount differs ({src.canonical_label()} vs "
                    f"{tgt.canonical_label()}); verify the original documents."
                ),
                "rights_impact": None,
            }
        ]

    # One side specifies an explicit currency amount while the other has none
    if (len(source_amounts) == 1 and not target_amounts) or (
        not source_amounts and len(target_amounts) == 1
    ):
        src_val = source_amounts[0].canonical_label() if source_amounts else None
        tgt_val = target_amounts[0].canonical_label() if target_amounts else None
        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": src_val,
                "target_value": tgt_val,
                "explanation": (
                    "Only one side specifies an explicit currency amount; review manually "
                    "to confirm whether an amount was omitted or phrased non-numerically."
                ),
                "rights_impact": None,
            }
        ]

    # Multiple amounts on either side: check exact multiset match first before flagging review
    src_labels = sorted(a.canonical_label() for a in source_amounts)
    tgt_labels = sorted(a.canonical_label() for a in target_amounts)
    if src_labels == tgt_labels:
        return []

    return [
        {
            "type": "REVIEW_REQUIRED",
            "severity": "info",
            "source_value": "; ".join(a.canonical_label() for a in source_amounts) or None,
            "target_value": "; ".join(a.canonical_label() for a in target_amounts) or None,
            "explanation": (
                "Multiple or non-aligned financial amounts detected across clauses; "
                "manual review required rather than guessing pairwise correspondence."
            ),
            "rights_impact": None,
        }
    ]
