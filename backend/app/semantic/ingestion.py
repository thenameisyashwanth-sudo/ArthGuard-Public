import re
from collections.abc import Iterator
from itertools import chain
from typing import Literal

import pymupdf

from .models import Clause, ExtractResponse

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_CHARS = 20_000
MAX_DOCUMENT_CLAUSES = 30

_PASTE_FALLBACK = "Use a PDF with selectable text or paste the document text into the audit."
_HEADING = re.compile(r"[ \t]*##[ \t]+(\S.*)")
_BULLET = re.compile(
    r"[ \t]*(?:(?:[-+*–—]|\(\d+\)|\d+[.)])[ \t]+|[•‣◦▪●][ \t]*)(?=\S)"
)
_SENTENCE_END = re.compile(r"""[.!?…。！？।॥]+["'”’»)\]]*(?=\s|$)""")
_DOTTED_DATE = re.compile(
    r"(?<!\d)\d{1,4}[ \t]*\.[ \t]*\d{1,2}[ \t]*\.[ \t]*\d{1,4}(?!\d)"
)
_NUMBER_ABBREVIATION = re.compile(r"(?<!\w)No\.(?=\s+[A-Z/\-]*\d)", re.IGNORECASE)
_LATIN_INITIALS = re.compile(r"(?<!\w)[A-Z]\.(?:\s*[A-Z]\.)+")
_TAMIL_BASE_LETTER = r"[\u0B85-\u0BB9]"
_TAMIL_MARKS = r"\u0BBE-\u0BCD\u0BD7"
_TAMIL_LETTER = rf"{_TAMIL_BASE_LETTER}[{_TAMIL_MARKS}]*"
_TAMIL_INITIALS = re.compile(
    rf"(?<![\w{_TAMIL_MARKS}]){_TAMIL_LETTER}\.(?:\s*{_TAMIL_LETTER}\.)*"
    rf"\s*{_TAMIL_LETTER}(?![\w{_TAMIL_MARKS}])(?:\.(?![.!?]))?"
)
_TAMIL_UNMARKED_LETTER = re.compile(
    rf"(?<![\w{_TAMIL_MARKS}]){_TAMIL_BASE_LETTER}(?![\w{_TAMIL_MARKS}])"
)
_ABBREVIATION = re.compile(
    r"(?<!\w)(?:Rs|Dr|Mr|Mrs|Ms|Prof|St|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|"
    r"Oct|Nov|Dec|ரூ|திரு|திருமதி|கி\.(?:மு|பி))\.$|(?:[A-Za-z]\.){2,}$",
    re.IGNORECASE,
)


class InputTooLargeError(ValueError):
    """A document exceeds the application limits."""


class EmptyDocumentError(ValueError):
    """A pasted document contains no clauses."""


class UnreadablePdfError(ValueError):
    """The upload is not a readable PDF with selectable text."""


def extract_pdf(data: bytes) -> ExtractResponse:
    if len(data) > MAX_PDF_BYTES:
        raise InputTooLargeError(
            "The PDF exceeds 5 MB (5,242,880 bytes). Upload a smaller PDF or paste an excerpt."
        )
    if not data:
        raise UnreadablePdfError(f"The PDF is empty. {_PASTE_FALLBACK}")

    page_texts = []
    pages_without_text = 0
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if not document.is_pdf:
                raise UnreadablePdfError(f"The upload is not a PDF. {_PASTE_FALLBACK}")
            if document.needs_pass:
                raise UnreadablePdfError(f"The PDF is password-protected. {_PASTE_FALLBACK}")
            for page in document:
                blocks = page.get_text("blocks", sort=True)
                text = "\n\n".join(
                    block[4].strip()
                    for block in blocks
                    if block[6] == 0 and block[4].strip()
                )
                if any(char.isalnum() for char in text):
                    page_texts.append(text)
                else:
                    pages_without_text += 1
    except UnreadablePdfError:
        raise
    except (pymupdf.FileDataError, RuntimeError, ValueError):
        raise UnreadablePdfError(f"The PDF could not be read. {_PASTE_FALLBACK}") from None

    if not page_texts:
        raise UnreadablePdfError(f"The PDF has no selectable text. {_PASTE_FALLBACK}")
    warnings = []
    if pages_without_text:
        warnings.append(
            f"Selectable text was unavailable on {pages_without_text} of "
            f"{len(page_texts) + pages_without_text} pages. Review the PDF and paste any missing text."
        )
    return ExtractResponse(text="\n\n".join(page_texts), warnings=warnings)


def segment_document(text: str, prefix: Literal["s", "t"]) -> list[Clause]:
    side = "Source" if prefix == "s" else "Target"
    if len(text) > MAX_DOCUMENT_CHARS:
        raise InputTooLargeError(
            f"{side} text exceeds {MAX_DOCUMENT_CHARS:,} characters. Use a shorter excerpt."
        )

    clauses = []
    for block, section in _section_blocks(text):
        for sentence in _sentences(block):
            if len(clauses) == MAX_DOCUMENT_CLAUSES:
                raise InputTooLargeError(
                    f"{side} document exceeds {MAX_DOCUMENT_CLAUSES} clauses. Use a shorter excerpt."
                )
            clauses.append(Clause(id=f"{prefix}{len(clauses) + 1}", text=sentence, section=section))

    if not clauses:
        raise EmptyDocumentError(f"{side} document has no text clauses. Paste a nonblank excerpt.")
    return clauses


def _section_blocks(text: str) -> Iterator[tuple[str, str | None]]:
    section = None
    lines = []
    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        heading = _HEADING.fullmatch(line)
        if lines and (heading or not line.strip() or _list_marker(line)):
            yield "".join(lines), section
            lines.clear()
        if heading:
            section = heading[1].strip()
        elif line.strip():
            lines.append(raw_line)
    if lines:
        yield "".join(lines), section


def _list_marker(line: str) -> re.Match[str] | None:
    if _DOTTED_DATE.match(line.lstrip()):
        return None
    return _BULLET.match(line)


def _sentences(block: str) -> Iterator[str]:
    block = block.strip()
    marker = _list_marker(block)
    # Marked Tamil letters can also be complete sentences, as in "போ. வா.".
    tamil_initials = (
        match
        for match in _TAMIL_INITIALS.finditer(block)
        if _TAMIL_UNMARKED_LETTER.search(match.group())
    )
    protected_periods = {
        position
        for match in chain(
            _DOTTED_DATE.finditer(block),
            _NUMBER_ABBREVIATION.finditer(block),
            _LATIN_INITIALS.finditer(block),
            tamil_initials,
        )
        for position in range(match.start(), match.end())
        if block[position] == "."
    }
    start = 0
    for end in _SENTENCE_END.finditer(block, marker.end() if marker else 0):
        position = end.start()
        preceding = block[max(start, position - 16) : position + 1]
        if position in protected_periods or (block[position] == "." and _ABBREVIATION.search(preceding)):
            continue
        sentence = block[start : end.end()].strip()
        if sentence:
            yield sentence
        start = end.end()
    remainder = block[start:].strip()
    if remainder:
        yield remainder
