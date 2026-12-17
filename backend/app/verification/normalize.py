"""Unicode-safe normalization helpers for English and Tamil verification."""

from __future__ import annotations

import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_GROUPED_NUMBER_RE = re.compile(r"\b\d{1,3}(?:,\d{2,3})+(?:\.\d+)?\b")
_PLAIN_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def normalize_unicode_digits(text: str) -> str:
    """Convert Unicode decimal digits (e.g. Tamil/Devanagari/fullwidth) to ASCII digits.

    Preserves all Tamil combining vowel signs and pulli marks via NFC normalization.
    """
    nfc = unicodedata.normalize("NFC", text)
    chars: list[str] = []
    for ch in nfc:
        if "0" <= ch <= "9":
            chars.append(ch)
        elif ch.isdigit():
            try:
                chars.append(str(unicodedata.digit(ch)))
            except ValueError:
                chars.append(ch)
        else:
            chars.append(ch)
    return "".join(chars)


def normalize_text_for_matching(text: str) -> str:
    """Normalize text for deterministic rule matching while keeping Tamil diacritics intact."""
    no_zw = _ZERO_WIDTH_RE.sub("", text)
    digits_norm = normalize_unicode_digits(no_zw)
    return _WHITESPACE_RE.sub(" ", digits_norm).strip()


def parse_numeric_token(raw: str) -> float | None:
    """Parse an integer or decimal token with optional Indian/Western comma grouping."""
    cleaned = normalize_unicode_digits(raw).strip()
    if not cleaned:
        return None
    if "," in cleaned:
        if not re.fullmatch(r"\d{1,3}(?:,\d{2,3})*(?:\.\d+)?", cleaned):
            return None
        cleaned = cleaned.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def format_canonical_number(value: float) -> str:
    """Format a float without trailing .0 when integral."""
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    formatted = f"{value:.4f}".rstrip("0").rstrip(".")
    return formatted


def spans_overlap(span_a: tuple[int, int], span_b: tuple[int, int]) -> bool:
    """Return True if two half-open [start, end) character spans overlap."""
    return span_a[0] < span_b[1] and span_b[0] < span_a[1]


def mask_spans(text: str, spans: list[tuple[int, int]]) -> str:
    """Replace characters inside given spans with spaces, preserving indices."""
    if not spans:
        return text
    buf = list(text)
    length = len(buf)
    for start, end in spans:
        s = max(0, start)
        e = min(length, end)
        for idx in range(s, e):
            buf[idx] = " "
    return "".join(buf)
