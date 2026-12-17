"""Conservative bilingual eligibility and negation verification."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Double-negative or exception cues that require human review instead of naive polarity flipping
_DOUBLE_NEG_RE = re.compile(
    r"(?:"
    r"\bnot\s+(?:ineligible|disqualified|barred|excluded|prohibited|unavailable)\b"
    r"|\bcannot\s+be\s+(?:excluded|disqualified|barred)\b"
    r"|\bnot\s+only\b"
    r"|தகுதியற்றவர்கள?\s*அல்ல"
    r"|தகுதியற்றவர்\s*அல்ல"
    r"|விலக்கப்பட(?:க்\s*கூடாது|மாட்டார்கள்)"
    r")",
    re.IGNORECASE,
)

_CONDITIONAL_EXCEPTION_RE = re.compile(
    r"(?:"
    r"\b(?:unless|except(?:\s+for)?|notwithstanding|provided\s+that|subject\s+to|save\s+that)\b"
    r"|(?<!\w)தவிர(?=\s|$|[.,])"
    r"|நிபந்தனைக்குட்பட்டு"
    r"|இல்லாவிட்டால்"
    r")",
    re.IGNORECASE,
)

# Misleading negative idioms that do NOT indicate eligibility denial
_MISLEADING_NEG_RE = re.compile(
    r"(?:"
    r"\b(?:do\s+not\s+hesitate|need\s+not|not\s+required\s+to|no\s+(?:application\s+)?fee|not\s+later\s+than|not\s+exceeding)\b"
    r"|கட்டணம்\s+இல்லை"
    r"|தேவையில்லை"
    r"|மிகாமல்"
    r")",
    re.IGNORECASE,
)

# Explicit English/Tamil eligibility cues
_EN_NEG_ELIG_RE = re.compile(
    r"\b(?:"
    r"(?:are|is|be|shall\s+be)\s+not\s+eligible"
    r"|not\s+eligible"
    r"|ineligible"
    r"|disqualified(?:\s+from)?"
    r"|not\s+entitled(?:\s+to)?"
    r"|not\s+qualified"
    r"|barred\s+from\s+(?:applying|receiving)"
    r"|excluded\s+from\s+(?:the\s+)?(?:scheme|scholarship|benefit|program|programme)"
    r"|cannot\s+apply"
    r")\b",
    re.IGNORECASE,
)

_EN_POS_ELIG_RE = re.compile(
    r"\b(?:"
    r"(?:are|is|shall\s+be)\s+eligible"
    r"|eligible\s+(?:for|to)"
    r"|qualifies\s+(?:for|to)"
    r"|qualified\s+(?:for|to)"
    r"|entitled\s+to"
    r"|permitted\s+to\s+apply"
    r")\b",
    re.IGNORECASE,
)

_TA_NEG_ELIG_RE = re.compile(
    r"(?:"
    r"தகுதியற்ற(?:வர்|வர்கள்|தாக|து)?"
    r"|தகுதி\s*அற்ற(?:வர்|வர்கள்)?"
    r"|தகுதி\s*(?:இல்லை|யில்லை)"
    r"|தகுதியுடையவரல்ல(?:ர்)?"
    r"|விண்ணப்பிக்க\s*(?:முடியாது|கூடாது|இயலாது)"
    r"|விலக்கப்படுகிற(?:ார்|ார்கள்)"
    r")"
)

_TA_POS_ELIG_RE = re.compile(
    r"(?:"
    r"தகுதியுடைய(?:வர்|வர்கள்)"
    r"|தகுதியான(?:வர்|வர்கள்)"
    r"|தகுதி\s*உடைய(?:வர்|வர்கள்)"
    r"|தகுதி\s*(?:பெறுவர்|பெறுவார்கள்|பெறுகிறார்கள்)"
    r"|விண்ணப்பிக்கலாம்"
    r")"
)

# Threshold direction cues (e.g. "below Rs. 2,50,000" vs "ரூ. 2,50,000-க்கு மேல்")
_UPPER_BOUND_RE = re.compile(
    r"(?:\b(?:below|less\s+than|under|up\s+to|at\s+most|not\s+exceeding)\b|குறைவாக|கீழ்|உட்பட்ட|மிகாமல்)",
    re.IGNORECASE,
)
_LOWER_BOUND_RE = re.compile(
    r"(?:\b(?:above|more\s+than|over|exceeding|at\s+least|minimum)\b|மேல்|அதிகமாக|குறையாமல்|குறைந்தபட்சம்)",
    re.IGNORECASE,
)

# Coarse bilingual subject/domain anchor terms to ensure comparable contexts
_CONCEPT_MAP: dict[str, set[str]] = {
    "student": {"student", "students", "scholar", "மாணவர்", "மாணவர்கள்"},
    "applicant": {"applicant", "applicants", "candidate", "candidates", "விண்ணப்பதாரர்", "விண்ணப்பதாரர்கள்"},
    "scholarship": {"scholarship", "stipend", "fellowship", "உதவித்தொகை", "நிதியுதவி"},
    "income": {"income", "earning", "வருமானம்", "வருமான"},
    "scheme": {"scheme", "program", "programme", "benefit", "திட்டம்", "சலுகை"},
    "fee": {"fee", "fees", "tuition", "கட்டணம்"},
    "age": {"age", "வயது"},
    "citizen": {"citizen", "resident", "domicile", "குடிமகன்", "வாசி"},
}


@dataclass(frozen=True)
class EligibilityStance:
    polarity: int | None  # +1 eligible, -1 not eligible, None absent
    label: str | None
    bound_dir: str | None  # "upper" | "lower" | None
    bound_label: str | None
    ambiguous: bool
    concepts: frozenset[str]


def _extract_concepts(norm_text: str) -> frozenset[str]:
    lowered = norm_text.lower()
    found: set[str] = set()
    for concept, cues in _CONCEPT_MAP.items():
        if any(cue in lowered for cue in cues):
            found.add(concept)
    return frozenset(found)


def analyze_eligibility(norm_text: str, language: str) -> EligibilityStance:
    """Extract conservative eligibility polarity and threshold direction."""
    concepts = _extract_concepts(norm_text)

    if _DOUBLE_NEG_RE.search(norm_text):
        return EligibilityStance(
            polarity=None,
            label="double-negative phrasing",
            bound_dir=None,
            bound_label=None,
            ambiguous=True,
            concepts=concepts,
        )

    neg_match = (
        _TA_NEG_ELIG_RE.search(norm_text)
        if language == "ta"
        else _EN_NEG_ELIG_RE.search(norm_text)
    )
    # Remove matched negative span before checking positive substring to avoid overlap
    cleaned_for_pos = norm_text
    if neg_match:
        cleaned_for_pos = (
            norm_text[: neg_match.start()] + " " + norm_text[neg_match.end() :]
        )

    pos_match = (
        _TA_POS_ELIG_RE.search(cleaned_for_pos)
        if language == "ta"
        else _EN_POS_ELIG_RE.search(cleaned_for_pos)
    )

    upper_match = _UPPER_BOUND_RE.search(norm_text)
    lower_match = _LOWER_BOUND_RE.search(norm_text)

    bound_dir: str | None = None
    bound_label: str | None = None
    if upper_match and not lower_match:
        bound_dir = "upper"
        bound_label = upper_match.group(0).strip()
    elif lower_match and not upper_match:
        bound_dir = "lower"
        bound_label = lower_match.group(0).strip()

    has_exception = bool(_CONDITIONAL_EXCEPTION_RE.search(norm_text))
    has_misleading_neg = bool(_MISLEADING_NEG_RE.search(norm_text))

    # Both positive and negative eligibility cues in same clause -> complex/conditional
    if neg_match and pos_match:
        return EligibilityStance(
            polarity=None,
            label="mixed eligibility clauses",
            bound_dir=bound_dir,
            bound_label=bound_label,
            ambiguous=True,
            concepts=concepts,
        )

    if neg_match:
        return EligibilityStance(
            polarity=-1,
            label=neg_match.group(0).strip(),
            bound_dir=bound_dir,
            bound_label=bound_label,
            ambiguous=has_exception,
            concepts=concepts,
        )

    if pos_match:
        return EligibilityStance(
            polarity=1,
            label=pos_match.group(0).strip(),
            bound_dir=bound_dir,
            bound_label=bound_label,
            ambiguous=has_exception,
            concepts=concepts,
        )

    # Misleading negation without eligibility cue should not trigger false mismatch
    if has_misleading_neg and bound_dir is None:
        return EligibilityStance(
            polarity=None,
            label=None,
            bound_dir=None,
            bound_label=None,
            ambiguous=False,
            concepts=concepts,
        )

    return EligibilityStance(
        polarity=None,
        label=None,
        bound_dir=bound_dir,
        bound_label=bound_label,
        ambiguous=False,
        concepts=concepts,
    )


def compare_eligibility(
    source_norm: str,
    target_norm: str,
    source_language: str,
    target_language: str,
) -> list[dict]:
    """Detect conservative eligibility/negation polarity or bound-direction mismatches."""
    src = analyze_eligibility(source_norm, source_language)
    tgt = analyze_eligibility(target_norm, target_language)

    # Complex negation / exception / double negative -> REVIEW_REQUIRED
    if src.ambiguous or tgt.ambiguous:
        return [
            {
                "type": "REVIEW_REQUIRED",
                "severity": "info",
                "source_value": src.label,
                "target_value": tgt.label,
                "explanation": (
                    "Conditional exception, mixed polarity, or double-negative phrasing detected "
                    "in an eligibility context; human review required."
                ),
                "rights_impact": None,
            }
        ]

    # Check threshold direction inversion (e.g., "below" vs "above / மேல்")
    if (
        src.bound_dir is not None
        and tgt.bound_dir is not None
        and src.bound_dir != tgt.bound_dir
        and (
            src.polarity is not None
            or tgt.polarity is not None
            or bool(src.concepts & tgt.concepts)
        )
    ):
        return [
            {
                "type": "ELIGIBILITY_MISMATCH",
                "severity": "high",
                "source_value": src.bound_label,
                "target_value": tgt.bound_label,
                "explanation": (
                    f"Eligibility threshold direction is inverted ({src.bound_label} vs "
                    f"{tgt.bound_label}); verify qualifying criteria in both texts."
                ),
                "rights_impact": None,
            }
        ]

    if src.polarity is not None and tgt.polarity is not None:
        if src.polarity == tgt.polarity:
            return []

        # Require compatible subject/domain context if concept tags were identified on both sides
        if src.concepts and tgt.concepts and not (src.concepts & tgt.concepts):
            return [
                {
                    "type": "REVIEW_REQUIRED",
                    "severity": "info",
                    "source_value": src.label,
                    "target_value": tgt.label,
                    "explanation": (
                        "Opposite eligibility cues appear with differing subject terms; "
                        "confirm whether both clauses refer to the same group."
                    ),
                    "rights_impact": None,
                }
            ]

        return [
            {
                "type": "ELIGIBILITY_MISMATCH",
                "severity": "high",
                "source_value": src.label,
                "target_value": tgt.label,
                "explanation": (
                    f"Comparable eligibility polarity conflicts ({src.label} vs {tgt.label}); "
                    "verify the authoritative criteria."
                ),
                "rights_impact": None,
            }
        ]

    return []
