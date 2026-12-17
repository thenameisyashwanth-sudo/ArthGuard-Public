"""Deterministic English and Tamil date extraction and comparison."""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass

from .normalize import spans_overlap

ENGLISH_MONTHS: dict[str, int] = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

TAMIL_MONTHS: dict[str, int] = {
    "ஜனவரி": 1,
    "பிப்ரவரி": 2,
    "பெப்ரவரி": 2,
    "மார்ச்": 3,
    "ஏப்ரல்": 4,
    "மே": 5,
    "ஜூன்": 6,
    "ஜூலை": 7,
    "ஆகஸ்ட்": 8,
    "ஆகஸ்டு": 8,
    "செப்டம்பர்": 9,
    "அக்டோபர்": 10,
    "நவம்பர்": 11,
    "டிசம்பர்": 12,
}

ALL_MONTHS: dict[str, int] = {**ENGLISH_MONTHS, **TAMIL_MONTHS}

_MONTH_NAMES_BY_LEN = sorted(ALL_MONTHS.keys(), key=len, reverse=True)
_MONTH_PATTERN = "(?:" + "|".join(re.escape(m) for m in _MONTH_NAMES_BY_LEN) + ")"

_ISO_DATE_RE = re.compile(r"\b(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})\b")

# Numeric slash/dash dates like 01/02/2027 or 31-01-2027
_NUMERIC_DATE_RE = re.compile(
    r"\b(?P<p1>\d{1,2})[/-](?P<p2>\d{1,2})[/-](?P<year>\d{2,4})\b"
)

# Month Day(, Year) — e.g. "January 31", "January 31st, 2027", "ஜனவரி 31, 2027"
_MONTH_FIRST_RE = re.compile(
    rf"(?<![A-Za-z0-9\u0B80-\u0BFF])"
    rf"(?P<month>{_MONTH_PATTERN})"
    rf"(?:\s*(?:மாதம்|-ஆம் தேதி|ஆம் தேதி))?"
    rf"\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th|-?(?:ஆம்\s*தேதி|ஆம்|ம்))?"
    rf"(?:\s*,?\s*(?P<year>\d{{4}}))?"
    rf"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Day Month(, Year) — e.g. "31 January", "31st of January, 2027", "31 ஜனவரி 2027"
_DAY_FIRST_RE = re.compile(
    rf"(?<![0-9])"
    rf"(?P<day>\d{{1,2}})(?:st|nd|rd|th|-?(?:ஆம்\s*தேதி|ஆம்|ம்))?"
    rf"(?:\s+of)?\s+(?P<month>{_MONTH_PATTERN})"
    rf"(?:\s*,?\s*(?P<year>\d{{4}}))?"
    rf"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Year Month Day — e.g. "2027 ஜனவரி 31"
_YEAR_MONTH_DAY_RE = re.compile(
    rf"(?<![0-9])(?P<year>\d{{4}})\s+(?P<month>{_MONTH_PATTERN})\s+(?P<day>\d{{1,2}})"
    rf"(?:st|nd|rd|th|-?(?:ஆம்\s*தேதி|ஆம்|ம்))?(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Month Year only — e.g. "January 2027", "ஜனவரி 2027"
_MONTH_YEAR_RE = re.compile(
    rf"(?<![A-Za-z0-9\u0B80-\u0BFF])"
    rf"(?P<month>{_MONTH_PATTERN})\s*,?\s*(?P<year>(?:19|20)\d{{2}})"
    rf"(?![0-9])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DateMention:
    raw: str
    year: int | None
    month: int | None
    day: int | None
    is_ambiguous: bool
    start: int
    end: int

    @property
    def granularity(self) -> str:
        if self.is_ambiguous:
            return "ambiguous"
        if self.year is not None and self.month is not None and self.day is not None:
            return "ymd"
        if self.month is not None and self.day is not None:
            return "md"
        if self.year is not None and self.month is not None:
            return "ym"
        return "ambiguous"

    def canonical_label(self) -> str:
        if self.is_ambiguous:
            return f"ambiguous:{self.raw}"
        if self.year is not None and self.month is not None and self.day is not None:
            return f"{self.year:04d}-{self.month:02d}-{self.day:02d}"
        if self.month is not None and self.day is not None:
            month_name = calendar.month_name[self.month]
            return f"{month_name} {self.day}"
        if self.year is not None and self.month is not None:
            month_name = calendar.month_name[self.month]
            return f"{month_name} {self.year:04d}"
        return self.raw


def _is_valid_day(year: int | None, month: int, day: int) -> bool:
    if not (1 <= month <= 12):
        return False
    ref_year = year if year is not None else 2024  # allow Feb 29 when year absent
    _, max_day = calendar.monthrange(ref_year, month)
    return 1 <= day <= max_day


def extract_dates(norm_text: str) -> list[DateMention]:
    """Extract ISO, named-month (EN/TA), and numeric dates with ambiguity tracking."""
    mentions: list[DateMention] = []

    def add_if_free(item: DateMention) -> None:
        span = (item.start, item.end)
        if not any(spans_overlap(span, (m.start, m.end)) for m in mentions):
            mentions.append(item)

    # 1. Unambiguous ISO dates YYYY-MM-DD
    for m in _ISO_DATE_RE.finditer(norm_text):
        year, month, day = int(m.group("year")), int(m.group("month")), int(m.group("day"))
        if _is_valid_day(year, month, day):
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=year,
                    month=month,
                    day=day,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 2. Year Month Day (e.g. 2027 ஜனவரி 31)
    for m in _YEAR_MONTH_DAY_RE.finditer(norm_text):
        year = int(m.group("year"))
        month = ALL_MONTHS.get(m.group("month").lower())
        day = int(m.group("day"))
        if month and _is_valid_day(year, month, day):
            add_if_free(
                DateMention(
                    raw=m.group(0).strip(),
                    year=year,
                    month=month,
                    day=day,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 3. Month Day(, Year)
    for m in _MONTH_FIRST_RE.finditer(norm_text):
        month = ALL_MONTHS.get(m.group("month").lower())
        day = int(m.group("day"))
        year = int(m.group("year")) if m.group("year") else None
        if month and _is_valid_day(year, month, day):
            add_if_free(
                DateMention(
                    raw=m.group(0).strip(),
                    year=year,
                    month=month,
                    day=day,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 4. Day Month(, Year)
    for m in _DAY_FIRST_RE.finditer(norm_text):
        day = int(m.group("day"))
        month = ALL_MONTHS.get(m.group("month").lower())
        year = int(m.group("year")) if m.group("year") else None
        if month and _is_valid_day(year, month, day):
            add_if_free(
                DateMention(
                    raw=m.group(0).strip(),
                    year=year,
                    month=month,
                    day=day,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 5. Month Year (when not already part of Month Day Year)
    for m in _MONTH_YEAR_RE.finditer(norm_text):
        month = ALL_MONTHS.get(m.group("month").lower())
        year = int(m.group("year"))
        if month:
            add_if_free(
                DateMention(
                    raw=m.group(0).strip(),
                    year=year,
                    month=month,
                    day=None,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    # 6. Numeric slash/dash dates (DD/MM/YYYY vs MM/DD/YYYY ambiguity check)
    for m in _NUMERIC_DATE_RE.finditer(norm_text):
        p1 = int(m.group("p1"))
        p2 = int(m.group("p2"))
        year_raw = m.group("year")
        if len(year_raw) == 2:
            # 2-digit year is ambiguous
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=None,
                    month=None,
                    day=None,
                    is_ambiguous=True,
                    start=m.start(),
                    end=m.end(),
                )
            )
            continue

        year = int(year_raw)
        if 1 <= p1 <= 12 and 1 <= p2 <= 12 and p1 != p2:
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=None,
                    month=None,
                    day=None,
                    is_ambiguous=True,
                    start=m.start(),
                    end=m.end(),
                )
            )
        elif p1 == p2 and 1 <= p1 <= 12:
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=year,
                    month=p1,
                    day=p2,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )
        elif p1 > 12 and 1 <= p2 <= 12 and _is_valid_day(year, p2, p1):
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=year,
                    month=p2,
                    day=p1,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )
        elif 1 <= p1 <= 12 and p2 > 12 and _is_valid_day(year, p1, p2):
            add_if_free(
                DateMention(
                    raw=m.group(0),
                    year=year,
                    month=p1,
                    day=p2,
                    is_ambiguous=False,
                    start=m.start(),
                    end=m.end(),
                )
            )

    mentions.sort(key=lambda item: item.start)
    return mentions


def compare_dates(
    source_dates: list[DateMention],
    target_dates: list[DateMention],
) -> list[dict]:
    """Compare extracted dates conservatively, respecting granularity and ambiguity."""
    if not source_dates and not target_dates:
        return []

    if any(d.is_ambiguous for d in source_dates + target_dates):
        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": "; ".join(d.canonical_label() for d in source_dates) or None,
                "target_value": "; ".join(d.canonical_label() for d in target_dates) or None,
                "explanation": (
                    "Ambiguous numeric date format detected (e.g., DD/MM vs MM/DD or 2-digit year); "
                    "human review required rather than guessing calendar order."
                ),
                "rights_impact": None,
            }
        ]

    if len(source_dates) == 1 and len(target_dates) == 1:
        src = source_dates[0]
        tgt = target_dates[0]

        if src.granularity == tgt.granularity:
            if (src.year, src.month, src.day) == (tgt.year, tgt.month, tgt.day):
                return []
            return [
                {
                    "type": "DATE_MISMATCH",
                    "severity": "high",
                    "source_value": src.canonical_label(),
                    "target_value": tgt.canonical_label(),
                    "explanation": (
                        f"Comparable date differs ({src.canonical_label()} vs "
                        f"{tgt.canonical_label()}); confirm the authoritative deadline or date."
                    ),
                    "rights_impact": None,
                }
            ]

        # Different granularities: e.g., "January 31" vs "January 15, 2027"
        if (
            src.month is not None
            and tgt.month is not None
            and src.day is not None
            and tgt.day is not None
        ):
            if (src.month, src.day) != (tgt.month, tgt.day):
                return [
                    {
                        "type": "DATE_MISMATCH",
                        "severity": "high",
                        "source_value": src.canonical_label(),
                        "target_value": tgt.canonical_label(),
                        "explanation": (
                            f"Calendar month/day differs ({src.canonical_label()} vs "
                            f"{tgt.canonical_label()}); review year omission separately."
                        ),
                        "rights_impact": None,
                    }
                ]
            return [
                {
                    "type": "REVIEW_REQUIRED",
                    "severity": "info",
                    "source_value": src.canonical_label(),
                    "target_value": tgt.canonical_label(),
                    "explanation": (
                        f"Month and day match ({src.canonical_label()} vs {tgt.canonical_label()}), "
                        "but one document omits the year; do not infer missing years automatically."
                    ),
                    "rights_impact": None,
                }
            ]

        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": src.canonical_label(),
                "target_value": tgt.canonical_label(),
                "explanation": (
                    f"Date granularities differ ({src.canonical_label()} vs "
                    f"{tgt.canonical_label()}); review manually."
                ),
                "rights_impact": None,
            }
        ]

    if (len(source_dates) == 1 and not target_dates) or (
        not source_dates and len(target_dates) == 1
    ):
        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": source_dates[0].canonical_label() if source_dates else None,
                "target_value": target_dates[0].canonical_label() if target_dates else None,
                "explanation": (
                    "Only one side specifies an explicit date; review manually to check "
                    "whether a deadline or date was omitted."
                ),
                "rights_impact": None,
            }
        ]

    src_labels = sorted(d.canonical_label() for d in source_dates)
    tgt_labels = sorted(d.canonical_label() for d in target_dates)
    if src_labels == tgt_labels:
        return []

    return [
        {
            "type": "REVIEW_REQUIRED",
            "severity": "info",
            "source_value": "; ".join(d.canonical_label() for d in source_dates) or None,
            "target_value": "; ".join(d.canonical_label() for d in target_dates) or None,
            "explanation": (
                "Multiple or non-aligned dates present across clauses; human review required "
                "to avoid pairing unrelated dates."
            ),
            "rights_impact": None,
        }
    ]
