"""End-to-end backend integration tests wiring FastAPI orchestration to real verification rules."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app import main
from app.semantic.param2 import DIMENSION, Param2Client


def _unit_vec(axis: int) -> list[float]:
    vec = [0.0] * DIMENSION
    vec[axis] = 1.0
    return vec


def _mixed_vec(axis_a: int, w_a: float, axis_b: int, w_b: float) -> list[float]:
    vec = [0.0] * DIMENSION
    vec[axis_a] = w_a
    vec[axis_b] = w_b
    return vec


def _run_api(method: str, path: str, **kwargs) -> httpx.Response:
    async def _call() -> httpx.Response:
        async with main.app.router.lifespan_context(main.app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main.app), base_url="http://test"
            ) as client:
                return await client.request(method, path, **kwargs)

    return asyncio.run(_call())


def test_real_verifier_loaded_and_invoked_on_government_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify load_verifier() loads app.verification.rules without mocks on POST /api/audit."""
    verifier = main.load_verifier()
    assert callable(verifier.verify_pair)
    assert callable(verifier.classify_rights)

    # 3 source clauses + 2 target clauses = 5 embeddings:
    # s1 <-> t1: cosine 1.0 (matched, Rs. 50000 vs ரூ. 5000 -> AMOUNT_MISMATCH + BENEFIT)
    # s2 <-> t2: cosine 1.0 (matched, Jan 31, 2027 vs ஜனவரி 15, 2027 -> DATE_MISMATCH + OPPORTUNITY)
    # s3 -> unmatched missing_target (fee waiver -> MISSING_CLAUSE + BENEFIT)
    vectors = [
        _unit_vec(0),  # s1
        _unit_vec(1),  # s2
        _unit_vec(2),  # s3
        _unit_vec(0),  # t1
        _unit_vec(1),  # t2
    ]

    def handle(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        data = [
            {"index": idx, "embedding": vectors[idx]}
            for idx, _ in enumerate(payload["input"])
        ]
        return httpx.Response(200, json={"data": data})

    def from_env(cls):
        return cls(
            "sk-integration-test",
            "https://param2.test/v1",
            transport=httpx.MockTransport(handle),
        )

    monkeypatch.setattr(Param2Client, "from_env", classmethod(from_env))

    response = _run_api(
        "POST",
        "/api/audit",
        json={
            "source_text": (
                "## Benefits\n"
                "The annual scholarship is Rs. 50,000.\n"
                "Applications must be submitted before January 31, 2027.\n"
                "The application fee is waived."
            ),
            "target_text": (
                "## நிதியுதவி\n"
                "வருடாந்திர உதவித்தொகை ரூ. 5,000 ஆகும்.\n"
                "விண்ணப்பங்களை ஜனவரி 15, 2027-க்குள் சமர்ப்பிக்க வேண்டும்."
            ),
            "source_language": "en",
            "target_language": "ta",
            "document_type": "government",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["similarity_matrix"]) == 3
    assert len(body["similarity_matrix"][0]) == 2
    assert body["coverage"]["matched_count"] == 2
    assert body["coverage"]["missing_source_counterpart_count"] == 1
    assert body["coverage"]["reference_pct"] == 66.7
    assert body["coverage"]["target_pct"] == 100.0
    assert body["coverage"]["sections"] == [
        {"section": "Benefits", "source_total": 3, "matched_count": 2, "reference_pct": 66.7}
    ]

    findings_by_type = {
        f["type"]: f
        for row in body["alignments"]
        for f in row["findings"]
    }
    assert findings_by_type["AMOUNT_MISMATCH"]["severity"] == "high"
    assert findings_by_type["AMOUNT_MISMATCH"]["rights_impact"] == "BENEFIT"
    assert findings_by_type["DATE_MISMATCH"]["severity"] == "high"
    assert findings_by_type["DATE_MISMATCH"]["rights_impact"] == "OPPORTUNITY"
    assert findings_by_type["MISSING_CLAUSE"]["rights_impact"] == "BENEFIT"


def test_real_verifier_wikipedia_mode_nulls_rights_and_downgrades_severity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ensure real verification + orchestration enforce Wikipedia rules and uncertain handling."""
    # s1 <-> t1: cosine 1.0 (matched, 2,381 poems vs 2,400 poems -> NUMBER_MISMATCH)
    # s2 <-> t2: cosine 0.72 (< 0.80 confident -> uncertain -> REVIEW_REQUIRED)
    vectors = [
        _unit_vec(0),
        _unit_vec(1),
        _unit_vec(0),
        _mixed_vec(1, 0.72, 2, 0.693974),
    ]

    def handle(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        data = [
            {"index": idx, "embedding": vectors[idx]}
            for idx, _ in enumerate(payload["input"])
        ]
        return httpx.Response(200, json={"data": data})

    def from_env(cls):
        return cls(
            "sk-integration-test",
            "https://param2.test/v1",
            transport=httpx.MockTransport(handle),
        )

    monkeypatch.setattr(Param2Client, "from_env", classmethod(from_env))

    response = _run_api(
        "POST",
        "/api/audit",
        json={
            "source_text": (
                "The Sangam corpus contains 2,381 poems.\n"
                "Scholarship grants in ancient academies were Rs. 50,000."
            ),
            "target_text": (
                "சங்க இலக்கியத் தொகுப்பில் 2,400 பாடல்கள் உள்ளன.\n"
                "உதவித்தொகை ரூ. 5,000."
            ),
            "source_language": "en",
            "target_language": "ta",
            "document_type": "wikipedia",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["coverage"]["matched_count"] == 1
    assert body["coverage"]["uncertain_count"] == 1
    assert body["coverage"]["reference_pct"] == 50.0
    assert body["coverage"]["sections"] == []

    statuses = [row["status"] for row in body["alignments"]]
    assert statuses == ["matched", "uncertain"]
    assert body["alignments"][0]["findings"][0]["type"] == "NUMBER_MISMATCH"
    assert body["alignments"][0]["findings"][0]["severity"] == "medium"
    assert body["alignments"][1]["findings"][0]["type"] == "REVIEW_REQUIRED"

    for row in body["alignments"]:
        for finding in row["findings"]:
            assert finding["rights_impact"] is None
            assert finding["severity"] != "high"


def test_evaluation_endpoint_handles_current_repo_artifacts() -> None:
    """GET /api/evaluation must return valid alignment/verification slots or null when pending."""
    response = _run_api(
        "GET",
        "/api/evaluation",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    body = response.json()
    assert set(body.keys()) == {"alignment", "verification"}
    assert body["alignment"] is None or body["alignment"]["task"] == "alignment"
    assert body["verification"] is None or body["verification"]["task"] == "verification"


def test_extract_and_audit_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify explicit HTTP error codes for unreadable/oversize PDFs and upstream 429/empty payloads."""
    import pymupdf

    # 1. Non-PDF bytes -> 400
    non_pdf = _run_api(
        "POST",
        "/api/extract",
        files={"file": ("notes.txt", b"not a pdf at all", "application/pdf")},
    )
    assert non_pdf.status_code == 400

    # 2. Empty file -> 400
    empty_pdf = _run_api(
        "POST",
        "/api/extract",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_pdf.status_code == 400

    # 3. Scanned/blank PDF with no selectable text -> 400
    doc = pymupdf.open()
    doc.new_page()
    blank_pdf_bytes = doc.tobytes()
    scanned_pdf = _run_api(
        "POST",
        "/api/extract",
        files={"file": ("scanned.pdf", blank_pdf_bytes, "application/pdf")},
    )
    assert scanned_pdf.status_code == 400
    assert "no selectable text" in scanned_pdf.json()["detail"].lower()

    # 4. Upstream 429 rate-limit / empty data -> sanitized 502
    def handle_429(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate_limited"})

    def from_env_429(cls):
        return cls(
            "sk-integration-test",
            "https://param2.test/v1",
            max_attempts=1,
            transport=httpx.MockTransport(handle_429),
        )

    monkeypatch.setattr(Param2Client, "from_env", classmethod(from_env_429))
    rate_limited = _run_api(
        "POST",
        "/api/audit",
        json={
            "source_text": "Scholarship is Rs. 50,000.",
            "target_text": "உதவித்தொகை ரூ. 50,000.",
            "source_language": "en",
            "target_language": "ta",
            "document_type": "government",
        },
    )
    assert rate_limited.status_code == 502
    assert "sk-integration-test" not in rate_limited.text

    def handle_empty_data(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": []})

    def from_env_empty(cls):
        return cls(
            "sk-integration-test",
            "https://param2.test/v1",
            max_attempts=1,
            transport=httpx.MockTransport(handle_empty_data),
        )

    monkeypatch.setattr(Param2Client, "from_env", classmethod(from_env_empty))
    empty_upstream = _run_api(
        "POST",
        "/api/audit",
        json={
            "source_text": "Scholarship is Rs. 50,000.",
            "target_text": "உதவித்தொகை ரூ. 50,000.",
            "source_language": "en",
            "target_language": "ta",
            "document_type": "government",
        },
    )
    assert empty_upstream.status_code == 502


def test_evaluation_adapter_handles_measured_pending_and_malformed_artifacts(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify GET /api/evaluation adapts raw measured alignment/hybrid schemas and rejects pending/malformed ones."""
    from pathlib import Path

    from app.evaluation_adapter import (
        adapt_alignment_artifact,
        adapt_hybrid_artifact,
        load_evaluation_bundle,
    )

    # 1. Pending / lexical-only / offline-mock artifacts must resolve to None
    assert adapt_alignment_artifact({"dataset_id": "x", "status": "awaiting_held_out_labels"}) is None
    assert (
        adapt_alignment_artifact(
            {
                "dataset_id": "x",
                "sample_counts": {"cases": 6},
                "methods": {
                    "lexical": {"status": "measured", "metrics": {"alignment_f1": 0.5}},
                    "semantic": {"status": "live_not_enabled", "metrics": None},
                },
            }
        )
        is None
    )
    assert (
        adapt_hybrid_artifact(
            {
                "status": "offline_mock_test",
                "evaluation_scope": "document_level_end_to_end_hybrid",
                "dataset_id": "x",
                "sample_counts": {"total_cases": 2, "held_out_cases": 2},
            }
        )
        is None
    )
    assert (
        adapt_hybrid_artifact(
            {
                "status": "live_measured",
                "evaluation_scope": "document_level_end_to_end_hybrid",
                "dataset_id": "cal-only",
                "split": "calibration",
                "sample_counts": {"total_cases": 6, "calibration_cases": 6, "held_out_cases": 0},
            }
        )
        is None
    )
    assert adapt_alignment_artifact({"dataset_id": "arthguard-calibration", "status": "measured"}) is None

    # 2. Malformed JSON files on disk safely resolve to None
    align_dir = tmp_path / "evaluation" / "alignment"
    verif_dir = tmp_path / "evaluation" / "verification"
    align_dir.mkdir(parents=True)
    verif_dir.mkdir(parents=True)
    (align_dir / "results.json").write_text("{broken json", encoding="utf-8")
    (verif_dir / "results.json").write_text("[]", encoding="utf-8")
    assert load_evaluation_bundle(Path(tmp_path)) == {"alignment": None, "verification": None}

    # 3. Synthetic measured schemas adapt cleanly to EvaluationBundle
    (align_dir / "results.json").write_text(
        json.dumps(
            {
                "dataset_id": "synthetic-test-align",
                "sample_counts": {"cases": 6, "source_clauses": 18, "target_clauses": 18, "gold_pairs": 16},
                "held_out_description": "Synthetic alignment test",
                "calibration_description": "Disjoint",
                "methods": {
                    "lexical": {
                        "status": "measured",
                        "thresholds": {"candidate_threshold": 0.05},
                        "metrics": {
                            "alignment_tp": 8,
                            "alignment_fp": 2,
                            "alignment_fn": 8,
                            "alignment_precision": 0.8,
                            "alignment_recall": 0.5,
                            "alignment_f1": 0.6154,
                            "omission_recall": 0.5,
                            "elapsed_ms": 4.2,
                        },
                    },
                    "semantic": {
                        "status": "measured",
                        "thresholds": {"candidate_threshold": 0.65},
                        "metrics": {
                            "alignment_tp": 15,
                            "alignment_fp": 0,
                            "alignment_fn": 1,
                            "alignment_precision": 1.0,
                            "alignment_recall": 0.9375,
                            "alignment_f1": 0.9677,
                            "omission_recall": 1.0,
                            "elapsed_ms": 120.0,
                        },
                        "usage": {"total_tokens": 250},
                    },
                },
                "limitations": ["Synthetic test artifact only."],
            }
        ),
        encoding="utf-8",
    )
    (verif_dir / "hybrid_held_out_results.json").write_text(
        json.dumps(
            {
                "status": "live_measured",
                "evaluation_scope": "document_level_end_to_end_hybrid",
                "model": "param2-embedding",
                "dataset_id": "synthetic-test-hybrid",
                "split": "held-out",
                "sample_counts": {
                    "total_cases": 6,
                    "calibration_cases": 0,
                    "held_out_cases": 6,
                    "ambiguous_pairs": 0,
                },
                "alignment_metrics": {"f1": 0.96, "omission_recall": 1.0},
                "verification_metrics": {
                    "discrepancy": {"tp": 2, "fp": 0, "fn": 1, "precision": 1.0, "recall": 0.6667, "f1": 0.8},
                    "case_binary_discrepancy": {"no_discrepancy_false_positive_rate": 0.0},
                    "exact_case_finding_set_accuracy": 0.8333,
                    "per_type_metrics": {"AMOUNT_MISMATCH": {"tp": 1, "fp": 0, "fn": 0}},
                },
                "usage": {"total_tokens": 300},
                "elapsed_ms": 140.5,
                "limitations": ["Synthetic test artifact only."],
                "measured_at": "2026-12-17T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(main, "_REPO_ROOT", Path(tmp_path))
    resp = _run_api("GET", "/api/evaluation")
    assert resp.status_code == 200
    body = resp.json()
    assert body["alignment"]["task"] == "alignment"
    assert [m["method"] for m in body["alignment"]["methods"]] == ["lexical", "embedding_only"]
    assert body["alignment"]["methods"][1]["tokens_used"] == 250
    assert body["verification"]["task"] == "verification"
    assert body["verification"]["methods"][0]["method"] == "hybrid"
    assert body["verification"]["methods"][0]["f1"] == 0.8
    assert body["verification"]["sample_counts"]["held_out_cases"] == 6
