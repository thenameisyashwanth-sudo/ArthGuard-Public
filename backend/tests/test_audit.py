import asyncio
import json
import math
from pathlib import Path
from types import SimpleNamespace

import httpx
import pymupdf
import pytest

from app import main
from app.semantic.ingestion import (
    MAX_DOCUMENT_CHARS,
    MAX_DOCUMENT_CLAUSES,
    MAX_PDF_BYTES,
    segment_document,
)
from app.semantic.param2 import DIMENSION, Param2Client


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("BHARATGEN_API_KEY", "")
    for variable in (
        "ARTHGUARD_CANDIDATE_THRESHOLD",
        "ARTHGUARD_CONFIDENT_THRESHOLD",
        "ARTHGUARD_AMBIGUITY_MARGIN",
    ):
        monkeypatch.delenv(variable, raising=False)

    def make_request(method, path, **kwargs):
        async def request():
            async with main.app.router.lifespan_context(main.app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=main.app), base_url="http://test"
                ) as client:
                    return await client.request(method, path, **kwargs)

        return asyncio.run(request())

    return make_request


@pytest.fixture
def provider(monkeypatch):
    def install(*vectors, response=None):
        remaining = iter(vectors)
        calls = []

        def handle(request):
            assert request.url == "https://param2.test/v1/embeddings"
            payload = json.loads(request.content)
            assert payload["model"] == "param2-embedding"
            calls.append(payload["input"])
            if response is not None:
                return response()
            data = [
                {"index": index, "embedding": next(remaining)}
                for index, _ in enumerate(payload["input"])
            ]
            return httpx.Response(200, json={"data": data[::-1]})

        def from_env(cls):
            return cls("test-key", "https://param2.test/v1", transport=httpx.MockTransport(handle))

        monkeypatch.setattr(Param2Client, "from_env", classmethod(from_env))
        return calls

    return install


@pytest.fixture
def verifier(monkeypatch):
    def install(*findings):
        verified = []
        classified = []

        def verify_pair(source_text, target_text, source_language, target_language):
            verified.append((source_text, target_text, source_language, target_language))
            return list(findings)

        def classify_rights(source_text, target_text, finding_type, document_type):
            classified.append((source_text, target_text, finding_type, document_type))
            return "BENEFIT"

        def import_rules(name):
            assert name == "app.verification.rules"
            return SimpleNamespace(verify_pair=verify_pair, classify_rights=classify_rights)

        monkeypatch.setattr(main, "import_module", import_rules)
        return verified, classified

    return install


def make_request(**overrides):
    return {
        "source_text": "The scholarship is available.",
        "target_text": "உதவித்தொகை கிடைக்கிறது.",
        "source_language": "en",
        "target_language": "ta",
        **overrides,
    }


def unit(axis):
    row = [0.0] * DIMENSION
    row[axis] = 1.0
    return row


def amount_finding():
    return {
        "type": "AMOUNT_MISMATCH",
        "severity": "high",
        "source_value": "50000 INR",
        "target_value": "5000 INR",
        "explanation": "Comparable scholarship amount differs; review original clauses.",
        "rights_impact": None,
    }


def test_segment_preserves_bullets_punctuation_dates_and_sections():
    source = (
        "Opening paragraph\r\ncontinued on the next line.\r\n\r\n"
        "## Benefits\r\n1. Receive Rs. 1,234.50 until Jan. 31, 2026. Bring ID.\r\n"
        "2) Apply by 31. 01. 2026.\r\n\r\n"
        "## Eligibility\r\n- Ineligible applicants must not apply."
    )
    assert [clause.model_dump() for clause in segment_document(source, "s")] == [
        {"id": "s1", "text": "Opening paragraph\r\ncontinued on the next line.", "section": None},
        {"id": "s2", "text": "1. Receive Rs. 1,234.50 until Jan. 31, 2026.", "section": "Benefits"},
        {"id": "s3", "text": "Bring ID.", "section": "Benefits"},
        {"id": "s4", "text": "2) Apply by 31. 01. 2026.", "section": "Benefits"},
        {"id": "s5", "text": "- Ineligible applicants must not apply.", "section": "Eligibility"},
    ]
    target = "## நிதியுதவி\n•ரூ. 1,234.50 கிடைக்கும்.\n•௩௧/௦௧/௨௦௨௬ வரை விண்ணப்பிக்கலாம்। தாமதிக்க வேண்டாம்."
    assert [clause.model_dump() for clause in segment_document(target, "t")] == [
        {"id": "t1", "text": "•ரூ. 1,234.50 கிடைக்கும்.", "section": "நிதியுதவி"},
        {"id": "t2", "text": "•௩௧/௦௧/௨௦௨௬ வரை விண்ணப்பிக்கலாம்।", "section": "நிதியுதவி"},
        {"id": "t3", "text": "தாமதிக்க வேண்டாம்.", "section": "நிதியுதவி"},
    ]


def test_segment_preserves_spaced_name_initials():
    sentence = (
        "U. V. Swaminatha Iyer and C. W. Thamotharampillai led the 19th-century "
        "print rediscovery of palm-leaf Sangam manuscripts."
    )
    following = "This is example A. The next example follows."
    clauses = segment_document(f"{sentence} {following}", "s")

    assert [clause.text for clause in clauses] == [
        sentence,
        "This is example A.",
        "The next example follows.",
    ]


def test_segment_preserves_initials_across_a_line_wrap():
    sentence = "Read A.\r\nP. J. Abdul Kalam's work and U.V. Swaminatha Iyer's work."

    assert [clause.text for clause in segment_document(sentence, "s")] == [sentence]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ப. ய", ["ப. ய"]),
        ("ப. ய.", ["ப. ய."]),
        ("ப. ய. யாழினி பேசினார். போ. வா.", ["ப. ய. யாழினி பேசினார்.", "போ.", "வா."]),
        ("உ. வே. சாமிநாதையர் எழுதினார்.", ["உ. வே. சாமிநாதையர் எழுதினார்."]),
        ("மு. க. பேசினார்.", ["மு. க. பேசினார்."]),
    ],
)
def test_segment_preserves_tamil_initials(text, expected):
    assert [clause.text for clause in segment_document(text, "t")] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("He arrived. He left.", ["He arrived.", "He left."]),
        ("Yes. No. Apply now.", ["Yes.", "No.", "Apply now."]),
        (
            "He met U. V. Swaminatha Iyer. They discussed literature.",
            ["He met U. V. Swaminatha Iyer.", "They discussed literature."],
        ),
        ("அவர் வந்தார். அவர் சென்றார்.", ["அவர் வந்தார்.", "அவர் சென்றார்."]),
    ],
    ids=["english", "short-english", "with-name-initials", "tamil"],
)
def test_segment_splits_at_sentence_boundaries(text, expected):
    assert [clause.text for clause in segment_document(text, "s")] == expected


@pytest.mark.parametrize(
    "text",
    [
        "சங்க காலம் கி.மு. 300 முதல் கி.பி. 300 வரை நீடித்தது.",
        "அவர் கி.பி. 1000 இல் வாழ்ந்தார்.",
        "U. V. Swaminatha Iyer studied Tamil literature.",
        "U.V. Swaminatha Iyer studied Tamil literature.",
        "C. W. Thamotharampillai preserved manuscripts.",
        "Read notice No. A-12 before applying.",
    ],
    ids=["tamil-era-range", "tamil-era-year", "spaced-uv", "compact-uv", "spaced-cw", "notice-number"],
)
def test_segment_keeps_single_clause_with_abbreviations(text):
    assert [clause.text for clause in segment_document(text, "s")] == [text]


def test_exact_character_and_clause_limits_are_allowed():
    assert len(segment_document("a" * MAX_DOCUMENT_CHARS, "s")[0].text) == MAX_DOCUMENT_CHARS
    assert len(segment_document("Clause. " * MAX_DOCUMENT_CLAUSES, "t")) == MAX_DOCUMENT_CLAUSES


def test_audit_uses_supplied_contract_fixture(api, provider, verifier):
    path = Path(__file__).resolve().parents[2] / "datasets" / "fixtures" / "v2_synthetic_audit.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    calls = provider(unit(0), unit(1), unit(0))
    verified, classified = verifier(amount_finding())

    response = api("POST", "/api/audit", json=fixture["request"])

    assert response.status_code == 200
    body = response.json()
    assert body["document_type"] == "government"
    assert body["source_title"] == fixture["request"]["source_title"]
    assert body["target_title"] == fixture["request"]["target_title"]
    assert body["source_url"] is None
    assert body["similarity_matrix"] == [[1.0], [0.0]]
    assert [
        {
            "source_id": row["source_id"],
            "target_id": row["target_id"],
            "status": row["status"],
            "finding_types": [finding["type"] for finding in row["findings"]],
        }
        for row in body["alignments"]
    ] == fixture["expected_alignments"]
    assert body["coverage"] == fixture["expected_coverage"]
    assert body["alignments"][0]["findings"] == [{**amount_finding(), "rights_impact": "BENEFIT"}]
    assert body["alignments"][1]["target_text"] is None
    assert body["alignments"][1]["similarity"] is None
    assert body["alignments"][1]["findings"][0]["rights_impact"] == "BENEFIT"

    original = "The scholarship amount is Rs. 50000."
    target = "உதவித்தொகை ரூ. 5000."
    omitted = "The application fee is waived."
    assert calls == [[original, omitted, target]]
    assert verified == [(original, target, "en", "ta")]
    assert classified == [
        (original, target, "AMOUNT_MISMATCH", "government"),
        (omitted, None, "MISSING_CLAUSE", "government"),
    ]


@pytest.mark.parametrize("document_type", ["wikipedia", "general"])
def test_audit_reordered_reverse_languages_missing_extra_and_provenance(
    api, provider, verifier, document_type
):
    provider(unit(0), unit(1), unit(2), unit(1), unit(3), unit(0))
    verified, classified = verifier(amount_finding())
    response = api("POST", "/api/audit", json=make_request(
        source_text="## நிதி\nமுதல்.\n## நாட்கள்\nஇரண்டாவது.\n## நிதி\nமூன்றாவது.",
        target_text="Second. Extra. First.",
        source_language="ta",
        target_language="en",
        document_type=document_type,
        source_url="https://reference.example.invalid/revision",
        target_url="https://target.example.invalid/revision",
        source_revision="123",
        target_revision="2026-12-17",
    ))
    assert response.status_code == 200
    body = response.json()
    assert body["document_type"] == document_type
    assert body["source_url"] == "https://reference.example.invalid/revision"
    assert body["target_url"] == "https://target.example.invalid/revision"
    assert body["source_revision"] == "123"
    assert body["target_revision"] == "2026-12-17"
    assert body["similarity_matrix"] == [[0, 0, 1], [1, 0, 0], [0, 0, 0]]
    assert [(r["source_id"], r["target_id"], r["status"]) for r in body["alignments"]] == [
        ("s1", "t3", "matched"),
        ("s2", "t1", "matched"),
        ("s3", None, "missing_target"),
        (None, "t2", "extra_target"),
    ]
    findings = [finding for row in body["alignments"] for finding in row["findings"]]
    assert [finding["type"] for finding in findings] == [
        "AMOUNT_MISMATCH", "AMOUNT_MISMATCH", "MISSING_CLAUSE", "EXTRA_CLAUSE"
    ]
    assert [finding["severity"] for finding in findings] == ["medium", "medium", "medium", "info"]
    assert all(finding["rights_impact"] is None for finding in findings)
    if document_type == "wikipedia":
        assert "knowledge coverage gap" in findings[2]["explanation"]
        assert "cover knowledge" in findings[3]["explanation"]
    assert verified == [
        ("முதல்.", "First.", "ta", "en"),
        ("இரண்டாவது.", "Second.", "ta", "en"),
    ]
    assert classified[-1] == (None, "Extra.", "EXTRA_CLAUSE", document_type)
    coverage = body["coverage"]
    assert coverage["reference_pct"] == coverage["target_pct"] == 66.7
    assert coverage["sections"] == [
        {"section": "நிதி", "source_total": 2, "matched_count": 1, "reference_pct": 50.0},
        {"section": "நாட்கள்", "source_total": 1, "matched_count": 1, "reference_pct": 100.0},
    ]


def test_near_tie_only_requests_review_and_is_excluded_from_coverage(api, provider, verifier):
    provider(unit(0), unit(0), unit(0))
    verified, classified = verifier()
    response = api("POST", "/api/audit", json=make_request(target_text="ஒன்று. இரண்டு."))
    assert response.status_code == 200
    body = response.json()
    paired, extra = body["alignments"]
    assert paired["status"] == "uncertain"
    assert paired["findings"][0]["type"] == "REVIEW_REQUIRED"
    assert paired["findings"][0]["rights_impact"] is None
    assert extra["status"] == "extra_target"
    assert not verified
    assert len(classified) == 1
    assert body["coverage"] == {
        "matched_count": 0,
        "uncertain_count": 1,
        "missing_source_counterpart_count": 0,
        "extra_target_count": 1,
        "source_total": 1,
        "target_total": 2,
        "reference_pct": 0.0,
        "target_pct": 0.0,
        "sections": [],
    }


def test_audit_uses_configured_thresholds(api, provider, verifier, monkeypatch):
    verifier()
    target = unit(0)
    target[0], target[1] = 0.76, math.sqrt(1 - 0.76**2)
    provider(unit(0), target)
    response = api("POST", "/api/audit", json=make_request())
    assert response.json()["alignments"][0]["status"] == "uncertain"

    monkeypatch.setenv("ARTHGUARD_CANDIDATE_THRESHOLD", "0.70")
    monkeypatch.setenv("ARTHGUARD_CONFIDENT_THRESHOLD", "0.75")
    monkeypatch.setenv("ARTHGUARD_AMBIGUITY_MARGIN", "0.01")
    provider(unit(0), target)
    response = api("POST", "/api/audit", json=make_request())
    assert response.json()["alignments"][0]["status"] == "matched"
    assert response.json()["document_type"] == "government"

    monkeypatch.setenv("ARTHGUARD_CANDIDATE_THRESHOLD", "0.85")
    response = api("POST", "/api/audit", json=make_request())
    assert response.status_code == 503
    assert "thresholds" in response.json()["detail"]


@pytest.mark.parametrize(("change", "status", "detail"), [
    ({"source_text": " \n"}, 400, "Source"),
    ({"target_text": "## Heading\n\n"}, 400, "Target"),
    ({"source_text": "x" * (MAX_DOCUMENT_CHARS + 1)}, 413, "20,000"),
    ({"target_text": "Clause. " * (MAX_DOCUMENT_CLAUSES + 1)}, 413, "30 clauses"),
    ({"target_language": "en"}, 400, "English and Tamil"),
    ({"target_language": "hi"}, 422, "target_language"),
    ({"document_type": "translation"}, 422, "document_type"),
    ({"target_text": None}, 422, "target_text"),
])
def test_audit_rejects_invalid_inputs_before_requesting_embeddings(api, provider, change, status, detail):
    calls = provider()
    response = api("POST", "/api/audit", json=make_request(**change))
    assert response.status_code == status
    assert detail in response.text
    assert not calls


def test_audit_returns_explicit_503_without_verifier_or_provider_call(api, provider, monkeypatch):
    calls = provider()

    def missing_rules(name):
        raise ModuleNotFoundError(name="app.verification")

    monkeypatch.setattr(main, "import_module", missing_rules)
    response = api("POST", "/api/audit", json=make_request())
    assert response.status_code == 503
    assert "Verification rules are unavailable" in response.json()["detail"]
    assert not calls


def test_audit_returns_503_for_missing_param2_configuration(api, verifier):
    verifier()
    response = api("POST", "/api/audit", json=make_request())
    assert response.status_code == 503
    assert "Param 2" in response.json()["detail"]


@pytest.mark.parametrize("upstream_status", [200, 401])
def test_audit_returns_sanitized_502_for_malformed_vectors_and_upstream_errors(
    api, provider, verifier, upstream_status
):
    verified, _ = verifier()
    calls = provider(response=lambda: httpx.Response(upstream_status, json={
        "data": [{"index": 0, "embedding": [0]}, {"index": 1, "embedding": [1]}],
        "detail": "private upstream content",
    }))
    response = api("POST", "/api/audit", json=make_request())
    assert response.status_code == 502
    assert "private upstream content" not in response.text
    assert len(calls) == 1
    assert not verified


def make_pdf(*pages):
    with pymupdf.open() as document:
        for content in pages:
            page = document.new_page()
            if content == "image":
                image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
                image.clear_with(180)
                page.insert_image(pymupdf.Rect(50, 50, 90, 90), pixmap=image)
            elif content:
                for index, line in enumerate(content):
                    page.insert_text((50, 50 + 30 * index), line)
        return document.tobytes()


def test_extract_returns_selectable_text_and_preserves_paragraphs(api):
    response = api("POST", "/api/extract", files={"file": (
        "notice.pdf", make_pdf(["## Benefits", "The amount is Rs. 50000.", "Bring ID."]), "application/pdf"
    )})
    assert response.status_code == 200
    assert response.json() == {
        "text": "## Benefits\n\nThe amount is Rs. 50000.\n\nBring ID.",
        "warnings": [],
    }
    assert [clause.section for clause in segment_document(response.json()["text"], "s")] == [
        "Benefits", "Benefits"
    ]


def test_extract_warns_for_partial_text_and_rejects_scan_with_paste_fallback(api):
    both = make_pdf(["The application fee is waived."], "image")
    partial = api("POST", "/api/extract", files={"file": ("mixed.pdf", both, "application/pdf")})
    assert partial.status_code == 200
    assert partial.json()["text"] == "The application fee is waived."
    assert "1 of 2 pages" in partial.json()["warnings"][0]

    for data in (make_pdf("image"), make_pdf(None), b"", b"broken PDF"):
        failed = api("POST", "/api/extract", files={"file": ("bad.pdf", data, "application/pdf")})
        assert failed.status_code == 400
        assert "paste" in failed.json()["detail"]


def test_extract_limits_multipart_file_and_requires_file_field(api):
    oversized = api("POST", "/api/extract", files={
        "file": ("large.pdf", b"x" * (MAX_PDF_BYTES + 1), "application/pdf")
    })
    assert oversized.status_code == 413
    assert "5,242,880" in oversized.json()["detail"]
    missing = api("POST", "/api/extract", data={"wrong": "value"})
    assert missing.status_code == 422


def test_post_preflight_only_allows_configured_origin(api):
    headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    }
    allowed = api("OPTIONS", "/api/audit", headers=headers)
    rejected = api("OPTIONS", "/api/extract", headers={**headers, "Origin": "http://localhost:5174"})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
