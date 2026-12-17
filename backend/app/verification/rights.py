"""Deterministic ArthRights impact classification for government notices."""

from __future__ import annotations

import re

from .normalize import normalize_text_for_matching

VALID_RIGHTS_IMPACTS: frozenset[str] = frozenset(
    {"BENEFIT", "OPPORTUNITY", "ELIGIBILITY", "OBLIGATION_SAFETY"}
)

_BENEFIT_RE = re.compile(
    r"(?:"
    r"\b(?:scholarship|stipend|fee\s*waiver|waived|waiver|refund|grant|subsidy|pension|"
    r"allowance|compensation|assistance|financial\s*aid|reimbursement|exemption)\b"
    r"|₹|rs\.?|inr|rupees?"
    r"|உதவித்தொகை|கட்டண\s*விலக்கு|கட்டணம்\s*தள்ளுபடி|தள்ளுபடி|நிதியுதவி|"
    r"மானியம்|ஓய்வூதியம்|இழப்பீடு|ஊக்கத்தொகை|ரூ\.?|ரூபாய்"
    r")",
    re.IGNORECASE,
)

_ELIGIBILITY_RE = re.compile(
    r"(?:"
    r"\b(?:eligible|eligibility|ineligible|qualify|qualified|disqualified|"
    r"income\s*(?:limit|ceiling|criteria)|age\s*limit|domicile|resident|excluded)\b"
    r"|தகுதி(?:யுடைய|யற்ற|யான|ல்லை|வரம்பு)?|வருமான\s*வரம்பு|வயது\s*வரம்பு|விலக்கப்படுகிற"
    r")",
    re.IGNORECASE,
)

_OPPORTUNITY_RE = re.compile(
    r"(?:"
    r"\b(?:deadline|last\s+date|due\s+date|closing\s+date|apply|application\s*(?:window|date|form|process)?|"
    r"submit|submission|on\s+or\s+before|counselling|counseling|interview|exam(?:ination)?\s+date)\b"
    r"|கடைசி\s*(?:நாள்|தேதி)|காலக்கெடு|விண்ணப்ப(?:ம்|ிக்க|ங்கள்|க்)|சமர்ப்பிக்க|தேர்வு\s*தேதி"
    r")",
    re.IGNORECASE,
)

_OBLIGATION_SAFETY_RE = re.compile(
    r"(?:"
    r"\b(?:must|mandatory|compulsory|required\s+to|attach|certificate|biometric|"
    r"verification|aadhaar|penalty|fine|warning|caution|safety|prohibited|liable)\b"
    r"|கட்டாயம்|சான்றிதழ்|ஆவணம்|ஆவணங்கள்|பயோமெட்ரிக்|சரிபார்ப்பு|"
    r"அபராதம்|எச்சரிக்கை|பாதுகாப்பு|கூடாது|இணைக்க\s*வேண்டும்|செய்ய\s*வேண்டும்"
    r")",
    re.IGNORECASE,
)


def classify_rights(
    source_text: str | None,
    target_text: str | None,
    finding_type: str,
    document_type: str,
) -> str | None:
    """Classify potential citizen-impact category strictly for government notices.

    Returns one of BENEFIT, OPPORTUNITY, ELIGIBILITY, OBLIGATION_SAFETY, or None.
    Never returns a category for wikipedia/general modes or uncertain findings.
    """
    if document_type != "government":
        return None

    if finding_type == "REVIEW_REQUIRED":
        return None

    # Inspect source for missing source clauses, target for extra clauses, both otherwise
    if finding_type == "MISSING_CLAUSE":
        evidence_parts = [source_text or ""]
    elif finding_type == "EXTRA_CLAUSE":
        evidence_parts = [target_text or ""]
    else:
        evidence_parts = [source_text or "", target_text or ""]

    combined = normalize_text_for_matching(" ".join(p for p in evidence_parts if p))
    if not combined:
        return None

    has_benefit = bool(_BENEFIT_RE.search(combined))
    has_elig = bool(_ELIGIBILITY_RE.search(combined))
    has_opp = bool(_OPPORTUNITY_RE.search(combined))
    has_oblig = bool(_OBLIGATION_SAFETY_RE.search(combined))

    if finding_type == "ELIGIBILITY_MISMATCH":
        return "ELIGIBILITY"

    if finding_type == "DATE_MISMATCH":
        if has_opp:
            return "OPPORTUNITY"
        if has_benefit:
            return "BENEFIT"
        if has_elig:
            return "ELIGIBILITY"
        if has_oblig:
            return "OBLIGATION_SAFETY"
        return None

    if finding_type == "AMOUNT_MISMATCH":
        # Fine/penalty amounts impact obligations; income-ceiling amounts impact eligibility
        if re.search(r"\b(?:penalty|fine)\b|அபராதம்", combined, re.IGNORECASE):
            return "OBLIGATION_SAFETY"
        if has_elig and not re.search(
            r"\b(?:scholarship|stipend|fee|waiver|grant|subsidy|pension|allowance)\b|"
            r"உதவித்தொகை|கட்டண|மானியம்|ஓய்வூதியம்",
            combined,
            re.IGNORECASE,
        ):
            return "ELIGIBILITY"
        if has_benefit:
            return "BENEFIT"
        return None

    if finding_type == "NUMBER_MISMATCH":
        if has_elig:
            return "ELIGIBILITY"
        if has_benefit:
            return "BENEFIT"
        if has_opp:
            return "OPPORTUNITY"
        if has_oblig:
            return "OBLIGATION_SAFETY"
        return None

    # MISSING_CLAUSE / EXTRA_CLAUSE / other deterministic findings
    if has_benefit:
        return "BENEFIT"
    if has_elig:
        return "ELIGIBILITY"
    if has_opp:
        return "OPPORTUNITY"
    if has_oblig:
        return "OBLIGATION_SAFETY"
    return None
