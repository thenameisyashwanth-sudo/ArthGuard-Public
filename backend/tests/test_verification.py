"""Comprehensive standalone tests for ArthGuard V2 deterministic verification & ArthRights."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

# Support running pytest from repo root or backend/ without installing the package
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.verification.rules import (  # noqa: E402
    VALID_FINDING_TYPES,
    VALID_SEVERITIES,
    classify_rights,
    verify_pair,
)

EXPECTED_FINDING_KEYS = {
    "type",
    "severity",
    "source_value",
    "target_value",
    "explanation",
    "rights_impact",
}


def assert_valid_findings_schema(findings: list[dict]) -> None:
    """Validate every finding matches API_CONTRACT.md Section 5 & 6."""
    assert isinstance(findings, list)
    for item in findings:
        assert set(item.keys()) == EXPECTED_FINDING_KEYS
        assert item["type"] in VALID_FINDING_TYPES
        assert item["severity"] in VALID_SEVERITIES
        assert item["source_value"] is None or isinstance(item["source_value"], str)
        assert item["target_value"] is None or isinstance(item["target_value"], str)
        assert isinstance(item["explanation"], str) and item["explanation"].strip()
        assert item["rights_impact"] is None


def test_public_function_signatures_and_independent_import() -> None:
    sig_verify = inspect.signature(verify_pair)
    assert list(sig_verify.parameters.keys()) == [
        "source_text",
        "target_text",
        "source_language",
        "target_language",
    ]

    sig_rights = inspect.signature(classify_rights)
    assert list(sig_rights.parameters.keys()) == [
        "source_text",
        "target_text",
        "finding_type",
        "document_type",
    ]


@pytest.mark.parametrize(
    ("src", "tgt", "src_lang", "tgt_lang"),
    [
        (
            "The scholarship is ₹50,000.",
            "The scholarship is Rs. 50000.",
            "en",
            "en",
        ),
        (
            "Grant of INR 50,000 is approved.",
            "Grant of 50,000 rupees is approved.",
            "en",
            "en",
        ),
        (
            "Annual family income below Rs. 2,50,000.",
            "Annual family income below Rs 250000.",
            "en",
            "en",
        ),
        (
            "The scholarship amount is Rs. 50,000.",
            "உதவித்தொகை ரூ. 50,000 ஆகும்.",
            "en",
            "ta",
        ),
        (
            "Assistance is ₹50,000.",
            "நிதியுதவி 50,000 ரூபாய்.",
            "en",
            "ta",
        ),
        (
            "Support of Rs. 1.5 lakh is provided.",
            "நிதியுதவி ₹1,50,000 வழங்கப்படும்.",
            "en",
            "ta",
        ),
        (
            "Grant is ரூ. 2 லட்சம்.",
            "Grant is Rs. 2,00,000.",
            "ta",
            "en",
        ),
        (
            "Scholarship is Rs. 50,000.",
            "உதவித்தொகை ரூ. ௫௦,௦௦௦ ஆகும்.",  # Tamil Unicode digits
            "en",
            "ta",
        ),
    ],
)
def test_equivalent_amounts_no_false_positives(
    src: str, tgt: str, src_lang: str, tgt_lang: str
) -> None:
    findings = verify_pair(src, tgt, src_lang, tgt_lang)
    assert_valid_findings_schema(findings)
    assert findings == []


def test_changed_financial_amount_english_and_tamil() -> None:
    findings_en = verify_pair(
        "The scholarship amount is ₹50,000.",
        "The scholarship amount is ₹5,000.",
        "en",
        "en",
    )
    assert_valid_findings_schema(findings_en)
    assert len(findings_en) == 1
    assert findings_en[0]["type"] == "AMOUNT_MISMATCH"
    assert findings_en[0]["severity"] == "high"
    assert findings_en[0]["source_value"] == "50000 INR"
    assert findings_en[0]["target_value"] == "5000 INR"

    findings_bilingual = verify_pair(
        "The annual scholarship amount is Rs. 50,000.",
        "வருடாந்திர உதவித்தொகை ரூ. 5,000 ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(findings_bilingual)
    assert len(findings_bilingual) == 1
    assert findings_bilingual[0]["type"] == "AMOUNT_MISMATCH"
    assert findings_bilingual[0]["source_value"] == "50000 INR"
    assert findings_bilingual[0]["target_value"] == "5000 INR"


def test_unicode_digits_amount_mismatch() -> None:
    findings = verify_pair(
        "The scholarship is Rs. 50,000.",
        "உதவித்தொகை ₹௫,௦௦௦ ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(findings)
    assert len(findings) == 1
    assert findings[0]["type"] == "AMOUNT_MISMATCH"
    assert findings[0]["source_value"] == "50000 INR"
    assert findings[0]["target_value"] == "5000 INR"


def test_multiple_amounts_and_incompatible_currencies_trigger_review_required() -> None:
    multi = verify_pair(
        "Tuition grant is Rs. 50,000 and book allowance is Rs. 5,000.",
        "உதவித்தொகை ரூ. 50,000 ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(multi)
    assert len(multi) == 1
    assert multi[0]["type"] == "REVIEW_REQUIRED"

    diff_currency = verify_pair(
        "Travel grant is USD 500.",
        "Travel grant is INR 500.",
        "en",
        "en",
    )
    assert_valid_findings_schema(diff_currency)
    assert len(diff_currency) == 1
    assert diff_currency[0]["type"] == "REVIEW_REQUIRED"


@pytest.mark.parametrize(
    ("src", "tgt", "src_lang", "tgt_lang"),
    [
        (
            "Deadline is January 31.",
            "Deadline is 31 January.",
            "en",
            "en",
        ),
        (
            "Last date is January 31, 2027.",
            "Last date is 2027-01-31.",
            "en",
            "en",
        ),
        (
            "Submit by January 31.",
            "ஜனவரி 31 அன்று சமர்ப்பிக்கவும்.",
            "en",
            "ta",
        ),
        (
            "Event on 31 ஜனவரி 2027.",
            "Event on 31st January, 2027.",
            "ta",
            "en",
        ),
        (
            "Notice issued on December 20.",
            "டிசம்பர் 20 அன்று அறிவிப்பு வெளியிடப்பட்டது.",
            "en",
            "ta",
        ),
    ],
)
def test_equivalent_dates_including_tamil_months(
    src: str, tgt: str, src_lang: str, tgt_lang: str
) -> None:
    findings = verify_pair(src, tgt, src_lang, tgt_lang)
    assert_valid_findings_schema(findings)
    assert findings == []


def test_changed_dates_detected_without_duplicate_number_findings() -> None:
    findings = verify_pair(
        "Applications must be submitted on or before January 31, 2027.",
        "விண்ணப்பங்களை ஜனவரி 15, 2027 அல்லது அதற்கு முன் சமர்ப்பிக்க வேண்டும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(findings)
    assert len(findings) == 1
    assert findings[0]["type"] == "DATE_MISMATCH"
    assert findings[0]["severity"] == "high"
    assert findings[0]["source_value"] == "2027-01-31"
    assert findings[0]["target_value"] == "2027-01-15"


def test_ambiguous_numeric_date_and_missing_year_require_review() -> None:
    ambig = verify_pair(
        "Submit before 01/02/2027.",
        "Submit before January 2, 2027.",
        "en",
        "en",
    )
    assert_valid_findings_schema(ambig)
    assert len(ambig) == 1
    assert ambig[0]["type"] == "REVIEW_REQUIRED"

    missing_year = verify_pair(
        "Submit before January 31.",
        "Submit before January 31, 2027.",
        "en",
        "en",
    )
    assert_valid_findings_schema(missing_year)
    assert len(missing_year) == 1
    assert missing_year[0]["type"] == "REVIEW_REQUIRED"


def test_percentages_and_compatible_units() -> None:
    eq_pct = verify_pair(
        "Minimum attendance required is 75%.",
        "குறைந்தபட்ச வருகை 75 சதவீதம் தேவை.",
        "en",
        "ta",
    )
    assert eq_pct == []

    diff_pct = verify_pair(
        "Minimum score is 50 percent.",
        "குறைந்தபட்ச மதிப்பெண் 60 சதவீதம்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(diff_pct)
    assert len(diff_pct) == 1
    assert diff_pct[0]["type"] == "NUMBER_MISMATCH"
    assert diff_pct[0]["severity"] == "medium"
    assert diff_pct[0]["source_value"] == "50%"
    assert diff_pct[0]["target_value"] == "60%"

    eq_dist = verify_pair(
        "Distance limit is 2 km.",
        "Distance limit is 2000 m.",
        "en",
        "en",
    )
    assert eq_dist == []

    eq_weeks = verify_pair(
        "Processing takes 2 weeks.",
        "செயலாக்கம் 14 நாட்கள் ஆகும்.",
        "en",
        "ta",
    )
    assert eq_weeks == []


def test_incompatible_units_and_leading_list_markers_handled_conservatively() -> None:
    incomp = verify_pair(
        "Maximum distance is 10 km.",
        "Maximum weight is 10 kg.",
        "en",
        "en",
    )
    assert_valid_findings_schema(incomp)
    assert len(incomp) == 1
    assert incomp[0]["type"] == "REVIEW_REQUIRED"

    month_vs_days = verify_pair(
        "Duration is 1 month.",
        "Duration is 30 days.",
        "en",
        "en",
    )
    assert_valid_findings_schema(month_vs_days)
    assert len(month_vs_days) == 1
    assert month_vs_days[0]["type"] == "REVIEW_REQUIRED"

    # Leading bullet marker "1. " must not trigger a single-sided number review
    bullet = verify_pair(
        "1. Applicants must carry photo ID.",
        "விண்ணப்பதாரர்கள் புகைப்பட அடையாள அட்டை கொண்டு வர வேண்டும்.",
        "en",
        "ta",
    )
    assert bullet == []


def test_age_limits_and_avoiding_duplicate_numerical_findings() -> None:
    age_range_eq = verify_pair(
        "Age limit is between 18 and 25 years.",
        "வயது வரம்பு 18 முதல் 25 வயது.",
        "en",
        "ta",
    )
    assert age_range_eq == []

    age_diff = verify_pair(
        "Applicants must be 18 years old.",
        "விண்ணப்பதாரர்கள் 21 வயது நிரம்பியிருக்க வேண்டும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(age_diff)
    assert len(age_diff) == 1
    assert age_diff[0]["type"] == "NUMBER_MISMATCH"

    # Ensure amount + date in same clause never emits extra NUMBER_MISMATCH
    combo = verify_pair(
        "Scholarship is Rs. 50,000 before January 31, 2027.",
        "உதவித்தொகை ரூ. 5,000 மற்றும் கடைசி நாள் ஜனவரி 15, 2027.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(combo)
    types = [f["type"] for f in combo]
    assert types == ["AMOUNT_MISMATCH", "DATE_MISMATCH"]


def test_eligibility_contradictions_monolingual_and_cross_language() -> None:
    en_contra = verify_pair(
        "Students are eligible for the scholarship.",
        "Students are not eligible for the scholarship.",
        "en",
        "en",
    )
    assert_valid_findings_schema(en_contra)
    assert len(en_contra) == 1
    assert en_contra[0]["type"] == "ELIGIBILITY_MISMATCH"
    assert en_contra[0]["severity"] == "high"

    ta_contra = verify_pair(
        "மாணவர்கள் உதவித்தொகை பெற தகுதியுடையவர்கள்.",
        "மாணவர்கள் உதவித்தொகை பெற தகுதியற்றவர்கள்.",
        "ta",
        "ta",
    )
    assert_valid_findings_schema(ta_contra)
    assert len(ta_contra) == 1
    assert ta_contra[0]["type"] == "ELIGIBILITY_MISMATCH"

    bilingual_eq = verify_pair(
        "Students are eligible for the scholarship.",
        "மாணவர்கள் உதவித்தொகை பெற தகுதியுடையவர்கள்.",
        "en",
        "ta",
    )
    assert bilingual_eq == []

    bilingual_contra = verify_pair(
        "Students are eligible for the scholarship.",
        "மாணவர்கள் உதவித்தொகை பெற தகுதியற்றவர்கள்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(bilingual_contra)
    assert len(bilingual_contra) == 1
    assert bilingual_contra[0]["type"] == "ELIGIBILITY_MISMATCH"

    threshold_flip = verify_pair(
        "Students whose annual family income is below Rs. 2,50,000 are eligible.",
        "குடும்ப ஆண்டு வருமானம் ரூ. 2,50,000-க்கு மேல் உள்ள மாணவர்கள் தகுதியுடையவர்கள்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(threshold_flip)
    assert any(f["type"] == "ELIGIBILITY_MISMATCH" for f in threshold_flip)


def test_misleading_negation_and_double_negatives_prevent_false_positives() -> None:
    misleading = verify_pair(
        "Do not hesitate to contact the office; no application fee is charged.",
        "அலுவலகத்தைத் தொடர்பு கொள்ள தயங்க வேண்டாம்; விண்ணப்பக் கட்டணம் இல்லை.",
        "en",
        "ta",
    )
    assert misleading == []

    double_neg = verify_pair(
        "Students are not ineligible for the hostel grant.",
        "Students are eligible for the hostel grant.",
        "en",
        "en",
    )
    assert_valid_findings_schema(double_neg)
    assert len(double_neg) == 1
    assert double_neg[0]["type"] == "REVIEW_REQUIRED"

    exception_clause = verify_pair(
        "Students are eligible unless they already receive another grant.",
        "மாணவர்கள் உதவித்தொகை பெற தகுதியுடையவர்கள்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(exception_clause)
    assert len(exception_clause) == 1
    assert exception_clause[0]["type"] == "REVIEW_REQUIRED"


def test_unsupported_or_plain_clauses_produce_no_hallucinated_findings() -> None:
    plain = verify_pair(
        "The regional office is open from Monday to Friday.",
        "மண்டல அலுவலகம் திங்கள் முதல் வெள்ளி வரை திறந்திருக்கும்.",
        "en",
        "ta",
    )
    assert plain == []


def test_classify_rights_government_categories_and_missing_benefits() -> None:
    assert (
        classify_rights(
            "The application fee is waived for eligible students.",
            None,
            "MISSING_CLAUSE",
            "government",
        )
        == "BENEFIT"
    )
    assert (
        classify_rights(
            "The annual scholarship is Rs. 50,000.",
            "உதவித்தொகை ரூ. 5,000.",
            "AMOUNT_MISMATCH",
            "government",
        )
        == "BENEFIT"
    )
    assert (
        classify_rights(
            "Applications must be submitted before January 31, 2027.",
            "விண்ணப்பங்களை ஜனவரி 15, 2027-க்குள் சமர்ப்பிக்க வேண்டும்.",
            "DATE_MISMATCH",
            "government",
        )
        == "OPPORTUNITY"
    )
    assert (
        classify_rights(
            "Students are eligible for the scheme.",
            "மாணவர்கள் தகுதியற்றவர்கள்.",
            "ELIGIBILITY_MISMATCH",
            "government",
        )
        == "ELIGIBILITY"
    )
    assert (
        classify_rights(
            None,
            "விண்ணப்பதாரர்கள் அருகிலுள்ள மையத்தில் பயோமெட்ரிக் சரிபார்ப்பு செய்ய வேண்டும்.",
            "EXTRA_CLAUSE",
            "government",
        )
        == "OBLIGATION_SAFETY"
    )
    # Insufficient evidence -> None
    assert (
        classify_rights(
            "The office is located near the central bus stand.",
            None,
            "MISSING_CLAUSE",
            "government",
        )
        is None
    )
    # Uncertain findings -> None
    assert (
        classify_rights(
            "Submit an income certificate.",
            "ஆவணங்களை இணைக்கவும்.",
            "REVIEW_REQUIRED",
            "government",
        )
        is None
    )


@pytest.mark.parametrize("mode", ["wikipedia", "general"])
@pytest.mark.parametrize(
    "finding_type",
    [
        "AMOUNT_MISMATCH",
        "DATE_MISMATCH",
        "NUMBER_MISMATCH",
        "ELIGIBILITY_MISMATCH",
        "MISSING_CLAUSE",
        "EXTRA_CLAUSE",
        "REVIEW_REQUIRED",
    ],
)
def test_wikipedia_and_general_modes_always_return_null_rights_impact(
    mode: str, finding_type: str
) -> None:
    impact = classify_rights(
        "The scholarship amount is Rs. 50,000 before January 31.",
        "உதவித்தொகை ரூ. 5,000 மற்றும் தகுதியற்றவர்கள்.",
        finding_type,
        mode,
    )
    assert impact is None


def test_wikipedia_factual_difference_works_without_rights_bias() -> None:
    findings = verify_pair(
        "The Sangam corpus contains 2,381 poems.",
        "சங்க இலக்கியத் தொகுப்பில் 2,400 பாடல்கள் உள்ளன.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(findings)
    assert len(findings) == 1
    assert findings[0]["type"] == "NUMBER_MISMATCH"
    assert (
        classify_rights(
            "The Sangam corpus contains 2,381 poems.",
            "சங்க இலக்கியத் தொகுப்பில் 2,400 பாடல்கள் உள்ளன.",
            findings[0]["type"],
            "wikipedia",
        )
        is None
    )

    multi_wiki = verify_pair(
        "The Sangam corpus contains 2,381 poems compiled before 300 CE.",
        "சங்க இலக்கியத் தொகுப்பில் 2,400 பாடல்கள் உள்ளன.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(multi_wiki)
    assert len(multi_wiki) == 1
    assert multi_wiki[0]["type"] == "REVIEW_REQUIRED"


def test_evaluation_runner_pending_and_metrics_calculation() -> None:
    eval_dir = _BACKEND_DIR.parent / "evaluation" / "verification"
    if str(eval_dir) not in sys.path:
        sys.path.insert(0, str(eval_dir))

    from evaluate import build_pending_result, evaluate_cases  # noqa: E402

    pending = build_pending_result(reason="Awaiting dataset")
    assert pending["status"] == "pending"
    assert pending["methods"] == []
    assert pending["sample_counts"]["held_out_cases"] == 0

    sample_cases = [
        {
            "case_id": "cal-1",
            "document_id": "doc-cal",
            "split": "calibration",
            "source_text": "Scholarship is Rs. 50,000.",
            "target_text": "உதவித்தொகை ரூ. 5,000.",
            "source_language": "en",
            "target_language": "ta",
            "expected_finding_type": "AMOUNT_MISMATCH",
            "is_ambiguous": False,
            "embedding_similarity": None,
        },
        {
            "case_id": "hold-1",
            "document_id": "doc-hold",
            "split": "held_out",
            "source_text": "Scholarship is Rs. 50,000.",
            "target_text": "உதவித்தொகை ரூ. 5,000.",
            "source_language": "en",
            "target_language": "ta",
            "expected_finding_type": "AMOUNT_MISMATCH",
            "is_ambiguous": False,
            "embedding_similarity": None,
        },
        {
            "case_id": "hold-2",
            "document_id": "doc-hold",
            "split": "held_out",
            "source_text": "Deadline is January 31.",
            "target_text": "கடைசி நாள் ஜனவரி 31.",
            "source_language": "en",
            "target_language": "ta",
            "expected_finding_type": None,
            "is_ambiguous": False,
            "embedding_similarity": None,
        },
        {
            "case_id": "hold-3",
            "document_id": "doc-hold",
            "split": "held_out",
            "source_text": "Submit before 01/02/2027.",
            "target_text": "ஜனவரி 2, 2027-க்குள் சமர்ப்பிக்கவும்.",
            "source_language": "en",
            "target_language": "ta",
            "expected_finding_type": "REVIEW_REQUIRED",
            "is_ambiguous": True,
            "embedding_similarity": None,
        },
    ]

    report = evaluate_cases(sample_cases, dataset_id="unit-test-runner")
    assert report["status"] == "measured"
    assert report["sample_counts"]["held_out_cases"] == 2
    assert report["sample_counts"]["ambiguous_cases"] == 1
    assert report["ambiguous_review_recall"] == 1.0

    emb_method = next(m for m in report["methods"] if m["method"] == "embedding_only")
    assert emb_method["precision"] is None
    assert emb_method["f1"] is None

    hyb_method = next(m for m in report["methods"] if m["method"] == "hybrid")
    assert hyb_method["tp"] == 1
    assert hyb_method["fp"] == 0
    assert hyb_method["fn"] == 0
    assert hyb_method["precision"] == 1.0
    assert hyb_method["recall"] == 1.0
    assert hyb_method["f1"] == 1.0


def test_regression_sentence_final_integers_decimals_and_versions() -> None:
    # Sentence-final integer followed by period must be extracted
    vac = verify_pair(
        "The total number of vacancies notified is 350.",
        "மொத்த காலிப் பணியிடங்களின் எண்ணிக்கை 450 ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(vac)
    assert len(vac) == 1
    assert vac[0]["type"] == "NUMBER_MISMATCH"
    assert vac[0]["source_value"] == "350"
    assert vac[0]["target_value"] == "450"

    # Equivalent sentence-final grouped integer
    assert (
        verify_pair(
            "Total seats allotted: 1,500.",
            "மொத்த இடங்கள் 1,500.",
            "en",
            "ta",
        )
        == []
    )

    # Decimal number followed by period
    dec = verify_pair(
        "Minimum CGPA is 6.5.",
        "குறைந்தபட்ச மதிப்பெண் 7.5.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(dec)
    assert len(dec) == 1
    assert dec[0]["type"] == "NUMBER_MISMATCH"
    assert dec[0]["source_value"] == "6.5"
    assert dec[0]["target_value"] == "7.5"

    # Version-like strings must not be split into decimal 2.1 vs 0
    assert (
        verify_pair(
            "Portal v2.1.0 is active.",
            "போர்டல் 2.1.0 செயல்பாட்டில் உள்ளது.",
            "en",
            "ta",
        )
        == []
    )

    # Masked date and currency must still never duplicate into bare numbers
    combo = verify_pair(
        "Grant is Rs. 50,000 before January 31, 2027.",
        "உதவித்தொகை ரூ. 50,000 மற்றும் கடைசி நாள் ஜனவரி 31, 2027.",
        "en",
        "ta",
    )
    assert combo == []


def test_regression_age_substring_and_bounded_intervening_context() -> None:
    # "dosage" must not match "age"
    dosage = verify_pair(
        "Paediatric liquid dosage is 500 ml.",
        "குழந்தைகளுக்கான மருந்து அளவு 250 மில்லி ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(dosage)
    assert len(dosage) == 1
    assert dosage[0]["type"] == "NUMBER_MISMATCH"
    assert dosage[0]["source_value"] == "500 ml"
    assert dosage[0]["target_value"] == "250 ml"

    # "Page" must not match "age"
    page = verify_pair(
        "See Page 12.",
        "பக்கம் 15 பார்க்கவும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(page)
    assert len(page) == 1
    assert page[0]["type"] == "NUMBER_MISMATCH"

    # Bounded intervening phrase between age limit and value
    age_diff = verify_pair(
        "The upper age limit for applicants is 28 years.",
        "அதிகபட்ச வயது வரம்பு 32 வயது ஆகும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(age_diff)
    assert len(age_diff) == 1
    assert age_diff[0]["type"] == "NUMBER_MISMATCH"
    assert age_diff[0]["source_value"] == "28 years (age)"
    assert age_diff[0]["target_value"] == "32 years (age)"

    # Bounded intervening phrase in age range (equivalent)
    assert (
        verify_pair(
            "Age limit for general candidates is between 18 and 30 years.",
            "பொதுப் பிரிவு விண்ணப்பதாரர்களுக்கான வயது வரம்பு 18 முதல் 30 வயது வரை.",
            "en",
            "ta",
        )
        == []
    )

    # Slash token in intervening phrase + Tamil ஆண்டுகள்
    assert (
        verify_pair(
            "Age limit for SC/ST candidates is 35 years.",
            "எஸ்சி/எஸ்டி விண்ணப்பதாரர்களுக்கான வயது வரம்பு 35 ஆண்டுகள்.",
            "en",
            "ta",
        )
        == []
    )

    # Cross-clause boundary protection: "5 years" after comma must NOT become age
    cross_clause = verify_pair(
        "Minimum age is 18, and applicants need 5 years of experience.",
        "குறைந்தபட்ச வயது 18, மற்றும் விண்ணப்பதாரர்களுக்கு 3 ஆண்டுகள் அனுபவம் தேவை.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(cross_clause)
    assert len(cross_clause) == 1
    assert cross_clause[0]["type"] == "REVIEW_REQUIRED"


def test_regression_tamil_clock_time_vs_duration_handling() -> None:
    # Unambiguous meridiem clock-time window (EN AM/PM == TA காலை/இரவு மணி)
    assert (
        verify_pair(
            "Library reading rooms remain open from 9 AM to 8 PM on weekdays.",
            "நூலக வாசிப்பு அறைகள் வார நாட்களில் காலை 9 மணி முதல் இரவு 8 மணி வரை திறந்திருக்கும்.",
            "en",
            "ta",
        )
        == []
    )

    # Explicit Tamil duration ("மணி நேரம்") == English hours
    assert (
        verify_pair(
            "Processing takes 2 hours.",
            "செயலாக்கம் 2 மணி நேரம் ஆகும்.",
            "en",
            "ta",
        )
        == []
    )

    # Conflicting meridiem / clock time -> NUMBER_MISMATCH
    clock_diff = verify_pair(
        "Office opens at 9 AM.",
        "அலுவலகம் இரவு 9 மணிக்கு திறக்கும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(clock_diff)
    assert len(clock_diff) == 1
    assert clock_diff[0]["type"] == "NUMBER_MISMATCH"
    assert clock_diff[0]["source_value"] == "09:00"
    assert clock_diff[0]["target_value"] == "21:00"

    # Bare Tamil "மணி" without duration or meridiem cue -> conservative REVIEW_REQUIRED
    bare_clock = verify_pair(
        "Meeting begins at 9 AM.",
        "கூட்டம் 9 மணிக்கு தொடங்கும்.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(bare_clock)
    assert len(bare_clock) == 1
    assert bare_clock[0]["type"] == "REVIEW_REQUIRED"

    bare_vs_hours = verify_pair(
        "Duration is 3 hours.",
        "நேரம் 3 மணிக்கு.",
        "en",
        "ta",
    )
    assert_valid_findings_schema(bare_vs_hours)
    assert len(bare_vs_hours) == 1
    assert bare_vs_hours[0]["type"] == "REVIEW_REQUIRED"
