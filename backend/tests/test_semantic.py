import asyncio
import json
import logging
from pathlib import Path

import httpx
import numpy as np
import pytest

from app.main import app
from app.semantic import param2
from app.semantic.alignment import Alignment, assign_matches, cosine_matrix
from app.semantic.param2 import DIMENSION, Param2Client, Param2ConfigError, Param2UpstreamError


def vector(axis=0, magnitude=3):
    values = [0] * DIMENSION
    values[axis] = magnitude
    return values


def response_with_vectors(*vectors):
    data = [{"index": index, "embedding": values} for index, values in enumerate(vectors)]
    return httpx.Response(200, json={"data": data[::-1]})


def test_health_and_exact_local_cors(monkeypatch):
    monkeypatch.setenv("BHARATGEN_API_KEY", "")

    async def request_health():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            health = await client.get("/api/health", headers={"Origin": "http://localhost:5173"})
            other = await client.get("/api/health", headers={"Origin": "http://localhost:5174"})
            return health, other

    health, other = asyncio.run(request_health())
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert health.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers


def test_param2_batch_order_cache_and_exact_text():
    axes = {"first": 0, "இரண்டாவது": 1, "third": 2, "first ": 3}
    sent = []

    def handle(request):
        assert request.method == "POST"
        assert request.url == "https://param2.test/v1/embeddings"
        assert request.headers["authorization"] == "Bearer test-key"
        payload = json.loads(request.content)
        assert payload["model"] == "param2-embedding"
        sent.append(payload["input"])
        return response_with_vectors(*(vector(axes[text]) for text in payload["input"]))

    with Param2Client(
        "test-key", "https://param2.test/v1/", batch_size=2, transport=httpx.MockTransport(handle)
    ) as client:
        rows = client.embed(["first", "இரண்டாவது", "first", "third"])
        assert rows.shape == (4, DIMENSION)
        np.testing.assert_array_equal(rows.argmax(axis=1), [0, 1, 0, 2])
        np.testing.assert_allclose(np.linalg.norm(rows, axis=1), np.ones(4))
        rows[:] = 0
        cached = client.embed(["third", "first ", "first"])
        np.testing.assert_array_equal(cached.argmax(axis=1), [2, 3, 0])
        np.testing.assert_array_equal(cached.max(axis=1), np.ones(3))
        assert client.embed([]).shape == (0, DIMENSION)
        with pytest.raises(ValueError, match="nonblank"):
            client.embed([" "])
    assert sent == [["first", "இரண்டாவது"], ["third"], ["first "]]


def test_param2_cache_eviction():
    calls = []

    def handle(request):
        calls.extend(json.loads(request.content)["input"])
        return response_with_vectors(vector())

    with Param2Client("test-key", cache_size=1, transport=httpx.MockTransport(handle)) as client:
        for text in ["one", "one", "two", "one"]:
            client.embed([text])
    assert calls == ["one", "two", "one"]


def test_param2_environment_is_backend_relative_and_process_values_win(monkeypatch, tmp_path):
    assert param2.ENV_FILE == Path(param2.__file__).resolve().parents[2] / ".env"
    env_file = tmp_path / "backend.env"
    env_file.write_text(
        "BHARATGEN_API_KEY=file-key\nBHARATGEN_BASE_URL=https://file.test/v1\n"
        "BHARATGEN_MODEL=param2-embedding\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(param2, "ENV_FILE", env_file)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("BHARATGEN_API_KEY=wrong-directory\n", encoding="utf-8")
    for name in ("BHARATGEN_API_KEY", "BHARATGEN_BASE_URL", "BHARATGEN_MODEL"):
        monkeypatch.delenv(name, raising=False)

    keys = []

    def handle(request):
        assert request.url.host == "file.test"
        keys.append(request.headers["authorization"])
        return response_with_vectors(vector())

    transport = httpx.MockTransport(handle)
    with Param2Client.from_env(transport=transport) as client:
        client.embed(["one"])
    monkeypatch.setenv("BHARATGEN_API_KEY", "process-key")
    with Param2Client.from_env(transport=transport) as client:
        client.embed(["one"])
    assert keys == ["Bearer file-key", "Bearer process-key"]

    monkeypatch.setenv("BHARATGEN_API_KEY", "")
    with pytest.raises(Param2ConfigError, match="BHARATGEN_API_KEY"):
        Param2Client.from_env(transport=transport)
    monkeypatch.setenv("BHARATGEN_MODEL", "different-model")
    with pytest.raises(Param2ConfigError, match="param2-embedding"):
        Param2Client.from_env(transport=transport)


@pytest.mark.parametrize(
    "records",
    [
        [],
        [{"index": 0, "embedding": [1]}],
        [{"index": 1, "embedding": vector()}],
        [{"index": 0.0, "embedding": vector()}],
        [{"index": False, "embedding": vector()}],
        [{"embedding": vector()}],
        [{"index": 0, "embedding": vector(magnitude=0)}],
        [{"index": 0, "embedding": vector(magnitude=float("nan"))}],
        [{"index": 0, "embedding": vector(magnitude=float("inf"))}],
        [{"index": 0, "embedding": vector(magnitude="3")}],
        [{"index": 0, "embedding": vector(magnitude=True)}],
    ],
)
def test_param2_rejects_invalid_batches_without_retry(records):
    attempts = 0

    def handle(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(200, content=json.dumps({"data": records}))

    with Param2Client("test-key", transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(Param2UpstreamError, match="invalid embedding batch"):
            client.embed(["one"])
    assert attempts == 1


def test_param2_rejects_duplicate_indices_and_does_not_cache_partial_data():
    good = response_with_vectors(vector(), vector(1))
    duplicate = httpx.Response(
        200, json={"data": [{"index": 0, "embedding": vector()}] * 2}
    )
    results = iter([duplicate, good])

    def handle(request):
        assert json.loads(request.content)["input"] == ["one", "two"]
        return next(results)

    with Param2Client("test-key", transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(Param2UpstreamError, match="invalid embedding batch"):
            client.embed(["one", "two"])
        np.testing.assert_array_equal(client.embed(["one", "two"]).argmax(axis=1), [0, 1])


def test_param2_sanitizes_malformed_json():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text="private body"))
    with Param2Client("test-key", transport=transport) as client:
        with pytest.raises(Param2UpstreamError, match="invalid embedding batch") as error:
            client.embed(["one"])
    assert "private body" not in str(error.value)


def test_param2_retries_transient_failures_and_redacts_logs(monkeypatch, caplog):
    delays = []
    monkeypatch.setattr(param2, "sleep", delays.append)
    attempts = iter([429, "timeout", 503, 200])

    def handle(request):
        assert request.extensions["timeout"] == dict.fromkeys(
            ("connect", "read", "write", "pool"), 2
        )
        status = next(attempts)
        if status == "timeout":
            raise httpx.ReadTimeout("private input and bearer secret", request=request)
        if status == 200:
            return httpx.Response(
                200,
                json={
                    "data": [{"index": 0, "embedding": vector(magnitude=1e308)}],
                    "usage": {"total_tokens": 7, "cost": "private input", "echo": "bearer secret"},
                },
            )
        return httpx.Response(status, text="private input and bearer secret")

    with caplog.at_level(logging.INFO), Param2Client(
        "bearer-secret", max_attempts=4, timeout_seconds=2, transport=httpx.MockTransport(handle)
    ) as client:
        result = client.embed(["private input"])
    assert result[0, 0] == 1
    assert delays == [0.25, 0.5, 1]
    assert "total_tokens" in caplog.text
    for secret in ("private input", "bearer secret", "bearer-secret"):
        assert secret not in caplog.text


@pytest.mark.parametrize(("status", "expected_attempts"), [(401, 1), (403, 1), (429, 3), (503, 3)])
def test_param2_retry_budget_and_sanitized_failures(monkeypatch, status, expected_attempts):
    delays = []
    monkeypatch.setattr(param2, "sleep", delays.append)
    attempts = 0

    def handle(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(status, text="secret response body")

    with Param2Client("test-key", transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(Param2UpstreamError, match=rf"failed \({status}\)") as error:
            client.embed(["one"])
    assert attempts == expected_attempts
    assert len(delays) == expected_attempts - 1
    assert "secret response body" not in str(error.value)


def test_cosine_matrix_and_alignment_preserve_order():
    source = [[3, 0, 0], [0, 2, 0], [0, 0, 6]]
    target = [[0, 4, 0], [1, 0, 0], [0, 0, -2]]
    scores = cosine_matrix(source, target)
    np.testing.assert_array_equal(scores, [[0, 1, 0], [1, 0, 0], [0, 0, -1]])
    assert assign_matches(scores) == [
        Alignment(0, 1, 1, "matched"),
        Alignment(1, 0, 1, "matched"),
        Alignment(2, None, None, "missing_target"),
        Alignment(None, 2, None, "extra_target"),
    ]


def test_assignment_maximizes_gain_over_gate_with_explicit_unmatched_options():
    assert assign_matches([[0.95, 0.76], [0.76, 0.64]]) == [
        Alignment(0, 0, 0.95, "matched"),
        Alignment(1, None, None, "missing_target"),
        Alignment(None, 1, None, "extra_target"),
    ]
    assert assign_matches([[0.92, 0.90], [0.88, 0.12]]) == [
        Alignment(0, 1, 0.90, "uncertain"),
        Alignment(1, 0, 0.88, "uncertain"),
    ]


@pytest.mark.parametrize("scores", [[[0.92, 0.90]], [[0.92], [0.90]], [[0.72]]])
def test_alignment_uncertainty_on_either_side_or_low_confidence(scores):
    assert assign_matches(scores)[0].status == "uncertain"


def test_configured_gates_margin_and_zero_gain():
    assert assign_matches([[0.65]]) == [
        Alignment(0, None, None, "missing_target"),
        Alignment(None, 0, None, "extra_target"),
    ]
    assert assign_matches(
        [[0.72, 0.70]], candidate_threshold=0.70, confident_threshold=0.71, ambiguity_margin=0.01
    )[0] == Alignment(0, 0, 0.72, "matched")
    assert assign_matches(
        [[0.72, 0.69]], candidate_threshold=0.70, confident_threshold=0.71, ambiguity_margin=0.10
    )[0] == Alignment(0, 0, 0.72, "matched")
    assert assign_matches(
        [[0.90, 0.87]], ambiguity_margin=0.03
    )[0] == Alignment(0, 0, 0.90, "uncertain")


def test_alignment_handles_empty_sides():
    assert assign_matches(np.empty((0, 0))) == []
    assert assign_matches(np.empty((0, 2))) == [
        Alignment(None, 0, None, "extra_target"),
        Alignment(None, 1, None, "extra_target"),
    ]
    assert assign_matches(cosine_matrix([[1, 0]], np.empty((0, 2)))) == [
        Alignment(0, None, None, "missing_target")
    ]


def test_alignment_rejects_invalid_vectors_scores_and_thresholds():
    with pytest.raises(ValueError, match="nonzero"):
        cosine_matrix([[0, 0]], [[0, 1]])
    with pytest.raises(ValueError, match="finite"):
        assign_matches([[np.nan]])
    with pytest.raises(ValueError, match="Thresholds"):
        assign_matches([[0.9]], candidate_threshold=0.9, confident_threshold=0.8)
