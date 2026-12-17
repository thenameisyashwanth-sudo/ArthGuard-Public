"""General numerical verification (percentages, ages, durations, clock times, units, counts).

Operates strictly outside already-recognized currency and date spans to prevent
duplicate numerical findings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .normalize import (
    format_canonical_number,
    mask_spans,
    parse_numeric_token,
    spans_overlap,
)

_NUM_TOKEN = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_NUM_TRAIL_GUARD = r"(?!(?:\.\d|\d|,\d))"

_LEADING_LIST_MARKER_RE = re.compile(r"^\s*(?:\(?\d{1,2}\)|\d{1,2}\.)\s+")

# Percentages: 50%, 50 percent, 50 per cent, 50 சதவீதம்
_PERCENT_RE = re.compile(
    rf"(?<![0-9.])(?P<num>{_NUM_TOKEN})\s*(?:%|per\s*cent|percent|சதவீதம்|சதவிகிதம்)",
    re.IGNORECASE,
)

# Age expressions: bounded pre-numeric context without crossing punctuation/digits
_EN_AGE_CUE = r"\b(?:(?:upper|lower|minimum|maximum|min\.?|max\.?)\s+)?age(?:\s+limit)?\b"
_TA_AGE_CUE = r"(?<![\u0B80-\u0BFF])(?:குறைந்தபட்ச|அதிகபட்ச)?\s*வயது(?:\s*வரம்பு)?"
_INTERVENING_WORDS = r"(?:\s+[A-Za-z\u0B80-\u0BFF'/-]+){0,4}"
_AGE_TRAIL_UNIT = r"(?:\s*(?:years?(?:\s+(?:of\s+age|old))?|yrs?(?:\s+old)?|வயது(?:\s*வரை)?|ஆண்டுகள்|வருடங்கள்))?"
_NON_AGE_UNIT_GUARD = (
    r"(?!\s*(?:%|per\s*cent|percent|சதவீதம்|சதவிகிதம்|"
    r"ml|mg|kg|km|cm|mm|g|m|l|rs\.?|inr|usd|rupees?|ரூ\.?|ரூபாய்|"
    r"மில்லி|கிலோ|கிலோமீட்டர்|மீட்டர்|லிட்டர்))"
)

_AGE_AFTER_RE = re.compile(
    rf"(?<![0-9.])(?P<num>{_NUM_TOKEN})\s*(?:years?\s+(?:of\s+age|old)|yrs?\s+old|வயது(?:\s*வரை)?)",
    re.IGNORECASE,
)
_AGE_BEFORE_RE = re.compile(
    rf"(?:{_EN_AGE_CUE}|{_TA_AGE_CUE})"
    rf"{_INTERVENING_WORDS}\s*(?:is|are|of|for|:|-|ஆகும்|வரை)?\s*"
    rf"(?P<num>{_NUM_TOKEN}){_NUM_TRAIL_GUARD}{_NON_AGE_UNIT_GUARD}{_AGE_TRAIL_UNIT}",
    re.IGNORECASE,
)
_AGE_RANGE_RE = re.compile(
    rf"(?:"
    rf"(?:{_EN_AGE_CUE}|{_TA_AGE_CUE})"
    rf"{_INTERVENING_WORDS}\s*(?:is|are|of|for|:|-|between)?\s*(?:between\s+)?"
    rf"(?P<n1>{_NUM_TOKEN})\s*(?:to|and|-|–|முதல்)\s*(?P<n2>{_NUM_TOKEN})"
    rf"\s*(?:years?(?:\s+(?:of\s+age|old))?|yrs?(?:\s+old)?|வயது(?:\s*வரை)?|ஆண்டுகள்|வருடங்கள்)?"
    rf"|"
    rf"(?P<n1b>{_NUM_TOKEN})\s*(?:to|and|-|–|முதல்)\s*(?P<n2b>{_NUM_TOKEN})"
    rf"\s*(?:years?\s+(?:of\s+age|old)|yrs?\s+old|வயது(?:\s*வரை)?)"
    rf")",
    re.IGNORECASE,
)

# Clock-time expressions (English AM/PM and Tamil meridiem + மணி; bare மணி is ambiguous)
_EN_CLOCK_RE = re.compile(
    r"\b(?P<hour>1[0-2]|0?[1-9])(?::(?P<minute>[0-5]\d))?\s*(?P<mer>a\.?m\.?|p\.?m\.?)(?![A-Za-z0-9])",
    re.IGNORECASE,
)

_TA_MERIDIEM_CLOCK_RE = re.compile(
    r"(?<![\u0B80-\u0BFF])(?P<mer>காலை|அதிகாலை|முற்பகல்|மதியம்|பிற்பகல்|மாலை|இரவு|நள்ளிரவு)\s+"
    r"(?P<hour>1[0-2]|0?[1-9])(?:[.:](?P<minute>[0-5]\d))?\s*"
    r"மணி(?!\s*நேர)(?:க்கு|க்கும்|யிலேயே|யில்)?(?![\u0B80-\u0BFF])"
)

_TA_DURATION_MANI_RE = re.compile(
    rf"(?<![0-9.])(?P<num>{_NUM_TOKEN})\s*மணி\s*நேர(?:ம்|த்தில்|த்திற்கு|த்திற்குள்|மாக|த்துக்கும்)?(?![\u0B80-\u0BFF])"
)

_TA_BARE_MANI_RE = re.compile(
    rf"(?<![0-9.])(?P<num>{_NUM_TOKEN})(?:[.:](?P<minute>[0-5]\d))?\s*மணி(?:க்கு|க்கும்|யில்)?(?![\u0B80-\u0BFF])"
)

# Deterministic duration & physical units (note: bare Tamil "மணி" removed; handled safely above)
_UNIT_SPECS: dict[str, tuple[str, str, float]] = {
    # Duration (weeks <-> days, hours <-> days; keep months & years separate from days)
    "hour": ("duration_hd", "hours", 1.0),
    "hours": ("duration_hd", "hours", 1.0),
    "hr": ("duration_hd", "hours", 1.0),
    "hrs": ("duration_hd", "hours", 1.0),
    "மணிநேரம்": ("duration_hd", "hours", 1.0),
    "day": ("duration_dw", "days", 1.0),
    "days": ("duration_dw", "days", 1.0),
    "நாள்": ("duration_dw", "days", 1.0),
    "நாட்கள்": ("duration_dw", "days", 1.0),
    "week": ("duration_dw", "days", 7.0),
    "weeks": ("duration_dw", "days", 7.0),
    "வாரம்": ("duration_dw", "days", 7.0),
    "வாரங்கள்": ("duration_dw", "days", 7.0),
    "month": ("duration_m", "months", 1.0),
    "months": ("duration_m", "months", 1.0),
    "மாதம்": ("duration_m", "months", 1.0),
    "மாதங்கள்": ("duration_m", "months", 1.0),
    "year": ("duration_y", "years", 1.0),
    "years": ("duration_y", "years", 1.0),
    "yr": ("duration_y", "years", 1.0),
    "yrs": ("duration_y", "years", 1.0),
    "ஆண்டு": ("duration_y", "years", 1.0),
    "ஆண்டுகள்": ("duration_y", "years", 1.0),
    "வருடம்": ("duration_y", "years", 1.0),
    "வருடங்கள்": ("duration_y", "years", 1.0),
    # Distance
    "m": ("length", "m", 1.0),
    "meter": ("length", "m", 1.0),
    "meters": ("length", "m", 1.0),
    "metre": ("length", "m", 1.0),
    "metres": ("length", "m", 1.0),
    "மீட்டர்": ("length", "m", 1.0),
    "km": ("length", "m", 1000.0),
    "kilometer": ("length", "m", 1000.0),
    "kilometers": ("length", "m", 1000.0),
    "kilometre": ("length", "m", 1000.0),
    "kilometres": ("length", "m", 1000.0),
    "கி.மீ": ("length", "m", 1000.0),
    "கிலோமீட்டர்": ("length", "m", 1000.0),
    # Mass
    "g": ("mass", "g", 1.0),
    "gram": ("mass", "g", 1.0),
    "grams": ("mass", "g", 1.0),
    "கிராம்": ("mass", "g", 1.0),
    "kg": ("mass", "g", 1000.0),
    "kilogram": ("mass", "g", 1000.0),
    "kilograms": ("mass", "g", 1000.0),
    "கிலோ": ("mass", "g", 1000.0),
    "கிலோகிராம்": ("mass", "g", 1000.0),
    # Volume
    "ml": ("volume", "ml", 1.0),
    "milliliter": ("volume", "ml", 1.0),
    "milliliters": ("volume", "ml", 1.0),
    "மில்லி": ("volume", "ml", 1.0),
    "l": ("volume", "ml", 1000.0),
    "liter": ("volume", "ml", 1000.0),
    "liters": ("volume", "ml", 1000.0),
    "litre": ("volume", "ml", 1000.0),
    "litres": ("volume", "ml", 1000.0),
    "லிட்டர்": ("volume", "ml", 1000.0),
}

_UNIT_WORDS_BY_LEN = sorted(_UNIT_SPECS.keys(), key=len, reverse=True)
_UNIT_ALT = "|".join(re.escape(u) for u in _UNIT_WORDS_BY_LEN)
_UNIT_NUM_RE = re.compile(
    rf"(?<![0-9.])(?P<num>{_NUM_TOKEN})\s*(?P<unit>{_UNIT_ALT})(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Standalone counts/quantities with optional scale multiplier (lakh/crore/thousand)
_COUNT_MULT_MAP: dict[str, float] = {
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
_COUNT_MULT_ALT = "|".join(re.escape(k) for k in _COUNT_MULT_MAP)
_BARE_NUM_RE = re.compile(
    rf"(?<![A-Za-z0-9.])(?P<num>{_NUM_TOKEN})(?:\s*(?P<mult>{_COUNT_MULT_ALT}))?{_NUM_TRAIL_GUARD}",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NumberMention:
    raw: str
    value: float
    family: str  # percent | age | clock_time | ambiguous_time | duration_* | length | mass | volume | count
    unit_label: str
    start: int
    end: int
    is_ambiguous: bool = False

    def canonical_label(self) -> str:
        if self.family == "clock_time":
            mins = int(round(self.value))
            return f"{mins // 60:02d}:{mins % 60:02d}"
        if self.family == "ambiguous_time":
            return f"ambiguous_time:{self.raw}"
        num_str = format_canonical_number(self.value)
        if self.unit_label == "%":
            return f"{num_str}%"
        if self.unit_label:
            return f"{num_str} {self.unit_label}"
        return num_str


def _to_24h_minutes_en(hour: int, minute: int, meridiem: str) -> int:
    is_pm = meridiem.lower().startswith("p")
    h24 = (hour % 12) + (12 if is_pm else 0)
    return h24 * 60 + minute


def _to_24h_minutes_ta(hour: int, minute: int, meridiem: str) -> int | None:
    """Convert unambiguous Tamil meridiem clock time to minutes since midnight."""
    if meridiem in {"காலை", "அதிகாலை", "முற்பகல்"}:
        h24 = 0 if hour == 12 else hour
        return h24 * 60 + minute
    if meridiem == "மதியம்":
        if hour == 12:
            return 12 * 60 + minute
        if 1 <= hour <= 4:
            return (hour + 12) * 60 + minute
        return None
    if meridiem in {"பிற்பகல்", "மாலை"}:
        h24 = 12 if hour == 12 else hour + 12
        return h24 * 60 + minute
    if meridiem == "இரவு":
        if 6 <= hour <= 11:
            return (hour + 12) * 60 + minute
        if hour == 12 or 1 <= hour <= 4:
            # இரவு 12/1-4 can mean midnight/late night; mark ambiguous if edge
            return None
        return None
    if meridiem == "நள்ளிரவு" and hour == 12:
        return minute
    return None


def extract_numbers(
    norm_text: str,
    excluded_spans: list[tuple[int, int]],
) -> list[NumberMention]:
    """Extract general numerical mentions while ignoring excluded currency/date spans."""
    masked = mask_spans(norm_text, excluded_spans)
    # Mask leading bullet/list markers like "1. " or "(2) "
    list_match = _LEADING_LIST_MARKER_RE.match(masked)
    if list_match:
        masked = mask_spans(masked, [(list_match.start(), list_match.end())])

    mentions: list[NumberMention] = []

    def add_if_free(item: NumberMention) -> None:
        span = (item.start, item.end)
        if not any(spans_overlap(span, (m.start, m.end)) for m in mentions):
            mentions.append(item)

    # 1. Percentages
    for m in _PERCENT_RE.finditer(masked):
        val = parse_numeric_token(m.group("num"))
        if val is not None:
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=val,
                    family="percent",
                    unit_label="%",
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 2. Explicit age ranges and single age mentions
    for m in _AGE_RANGE_RE.finditer(masked):
        raw1 = m.group("n1") or m.group("n1b")
        raw2 = m.group("n2") or m.group("n2b")
        v1 = parse_numeric_token(raw1) if raw1 else None
        v2 = parse_numeric_token(raw2) if raw2 else None
        if v1 is not None and v2 is not None and raw1 and raw2:
            g1 = "n1" if m.group("n1") else "n1b"
            g2 = "n2" if m.group("n2") else "n2b"
            _, e1 = m.span(g1)
            s2, _ = m.span(g2)
            add_if_free(
                NumberMention(
                    raw=raw1,
                    value=v1,
                    family="age",
                    unit_label="years (age)",
                    start=m.start(),
                    end=e1,
                )
            )
            add_if_free(
                NumberMention(
                    raw=raw2,
                    value=v2,
                    family="age",
                    unit_label="years (age)",
                    start=s2,
                    end=m.end(),
                )
            )

    for regex in (_AGE_AFTER_RE, _AGE_BEFORE_RE):
        for m in regex.finditer(masked):
            val = parse_numeric_token(m.group("num"))
            if val is not None:
                add_if_free(
                    NumberMention(
                        raw=m.group(0).strip(),
                        value=val,
                        family="age",
                        unit_label="years (age)",
                        start=m.start(),
                        end=m.end(),
                    )
                )

    # 3. Tamil explicit hours duration ("மணி நேரம்") before clock-time checks
    for m in _TA_DURATION_MANI_RE.finditer(masked):
        val = parse_numeric_token(m.group("num"))
        if val is not None:
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=val,
                    family="duration_hd",
                    unit_label="hours",
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 4. Clock-time expressions (EN AM/PM, TA explicit meridiem, and ambiguous bare மணி)
    for m in _EN_CLOCK_RE.finditer(masked):
        hour = int(m.group("hour"))
        minute = int(m.group("minute") or 0)
        mins = _to_24h_minutes_en(hour, minute, m.group("mer"))
        add_if_free(
            NumberMention(
                raw=m.group(0).strip(),
                value=float(mins),
                family="clock_time",
                unit_label="",
                start=m.start(),
                end=m.end(),
            )
        )

    for m in _TA_MERIDIEM_CLOCK_RE.finditer(masked):
        hour = int(m.group("hour"))
        minute = int(m.group("minute") or 0)
        mins = _to_24h_minutes_ta(hour, minute, m.group("mer"))
        if mins is not None:
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=float(mins),
                    family="clock_time",
                    unit_label="",
                    start=m.start(),
                    end=m.end(),
                )
            )
        else:
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=float(hour * 60 + minute),
                    family="ambiguous_time",
                    unit_label="",
                    start=m.start(),
                    end=m.end(),
                    is_ambiguous=True,
                )
            )

    for m in _TA_BARE_MANI_RE.finditer(masked):
        val = parse_numeric_token(m.group("num"))
        if val is not None:
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=val,
                    family="ambiguous_time",
                    unit_label="",
                    start=m.start(),
                    end=m.end(),
                    is_ambiguous=True,
                )
            )

    # 5. Deterministic measurement / duration units
    for m in _UNIT_NUM_RE.finditer(masked):
        val = parse_numeric_token(m.group("num"))
        spec = _UNIT_SPECS.get(m.group("unit").lower())
        if val is not None and spec is not None:
            family, canon_unit, factor = spec
            add_if_free(
                NumberMention(
                    raw=m.group(0).strip(),
                    value=val * factor,
                    family=family,
                    unit_label=canon_unit,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 6. Remaining bare numbers / scaled counts
    for m in _BARE_NUM_RE.finditer(masked):
        val = parse_numeric_token(m.group("num"))
        if val is None:
            continue
        mult = m.group("mult")
        factor = _COUNT_MULT_MAP.get(mult.lower(), 1.0) if mult else 1.0
        add_if_free(
            NumberMention(
                raw=m.group(0).strip(),
                value=val * factor,
                family="count",
                unit_label="",
                start=m.start(),
                end=m.end(),
            )
        )

    mentions.sort(key=lambda item: item.start)
    return mentions


def compare_numbers(
    source_numbers: list[NumberMention],
    target_numbers: list[NumberMention],
) -> list[dict]:
    """Compare non-currency, non-date numbers conservatively."""
    if not source_numbers and not target_numbers:
        return []

    if any(n.is_ambiguous for n in source_numbers + target_numbers):
        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": "; ".join(n.canonical_label() for n in source_numbers) or None,
                "target_value": "; ".join(n.canonical_label() for n in target_numbers) or None,
                "explanation": (
                    "Ambiguous time expression (e.g., bare Tamil 'மணி' without duration or meridiem cue) "
                    "requires human review rather than guessing clock time vs hours."
                ),
                "rights_impact": None,
            }
        ]

    if len(source_numbers) == 1 and len(target_numbers) == 1:
        src = source_numbers[0]
        tgt = target_numbers[0]

        if src.family != tgt.family:
            return [
                {
                    "type": "REVIEW_REQUIRED",
                    "severity": "info",
                    "source_value": src.canonical_label(),
                    "target_value": tgt.canonical_label(),
                    "explanation": (
                        f"Incompatible numerical units or contexts ({src.family} vs {tgt.family}); "
                        "manual review required rather than comparing across units."
                    ),
                    "rights_impact": None,
                }
            ]

        if abs(src.value - tgt.value) <= 1e-6:
            return []

        return [
            {
                "type": "NUMBER_MISMATCH",
                "severity": "medium",
                "source_value": src.canonical_label(),
                "target_value": tgt.canonical_label(),
                "explanation": (
                    f"Comparable numerical value differs ({src.canonical_label()} vs "
                    f"{tgt.canonical_label()}); confirm the original figures."
                ),
                "rights_impact": None,
            }
        ]

    # Exact multiset equality for multiple values (e.g., matching age ranges or clock-time windows)
    src_sig = sorted((n.family, round(n.value, 6)) for n in source_numbers)
    tgt_sig = sorted((n.family, round(n.value, 6)) for n in target_numbers)
    if src_sig == tgt_sig:
        return []

    # Multiple values or single-sided number -> REVIEW_REQUIRED rather than guessing
    return [
        {
            "type": "REVIEW_REQUIRED",
            "severity": "info",
            "source_value": "; ".join(n.canonical_label() for n in source_numbers) or None,
            "target_value": "; ".join(n.canonical_label() for n in target_numbers) or None,
            "explanation": (
                "Multiple numerical values or single-sided figures detected; "
                "manual review required to confirm alignment context."
            ),
            "rights_impact": None,
        }
    ]
