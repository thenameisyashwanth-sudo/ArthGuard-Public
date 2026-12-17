import logging
import math
import os
from collections import OrderedDict
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from typing import Self

import httpx
import numpy as np
from dotenv import dotenv_values
from numpy.typing import NDArray

from .vectors import normalize_rows

MODEL = "param2-embedding"
DIMENSION = 2048
DEFAULT_BASE_URL = "https://api-3cf4b59f.bharatgen.com/v1"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
logger = logging.getLogger(__name__)


class Param2ConfigError(ValueError):
    """The embedding service configuration is missing or invalid."""


class Param2UpstreamError(RuntimeError):
    """The embedding service failed or returned an invalid batch."""


class Param2Client:
    """Synchronous Param 2 client with a bounded, process-local LRU cache."""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        *,
        batch_size: int = 16,
        cache_size: int = 512,
        max_attempts: int = 3,
        timeout_seconds: float = 15,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        key = api_key.strip()
        if not key or not key.isascii() or any(not 33 <= ord(char) <= 126 for char in key):
            raise Param2ConfigError("Set BHARATGEN_API_KEY to a valid API key.")
        try:
            endpoint = httpx.URL(base_url.rstrip("/") + "/embeddings")
        except (httpx.InvalidURL, ValueError):
            raise Param2ConfigError("Set BHARATGEN_BASE_URL to a valid HTTPS base URL.") from None
        if (
            endpoint.scheme != "https"
            or not endpoint.host
            or endpoint.userinfo
            or endpoint.query
            or endpoint.fragment
        ):
            raise Param2ConfigError("Set BHARATGEN_BASE_URL to a valid HTTPS base URL.")
        if batch_size < 1 or cache_size < 0 or max_attempts < 1:
            raise ValueError("Batch size and attempts must be positive, and cache size nonnegative.")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("Timeout must be finite and positive.")

        self._endpoint = endpoint
        self._batch_size = batch_size
        self._cache_size = cache_size
        self._max_attempts = max_attempts
        self._cache: OrderedDict[tuple[str, bytes], NDArray[np.float64]] = OrderedDict()
        self._cache_lock = Lock()
        self._http = httpx.Client(
            headers={"Authorization": f"Bearer {key}"},
            timeout=httpx.Timeout(timeout_seconds, connect=min(timeout_seconds, 5)),
            follow_redirects=False,
            transport=transport,
        )

    @classmethod
    def from_env(cls, **options) -> Self:
        """Read backend/.env on demand, with process variables taking precedence."""
        file_values = dotenv_values(ENV_FILE, encoding="utf-8-sig", interpolate=False)
        model = os.environ.get("BHARATGEN_MODEL", file_values.get("BHARATGEN_MODEL") or MODEL)
        if model.strip() != MODEL:
            raise Param2ConfigError("BHARATGEN_MODEL must be param2-embedding.")
        api_key = os.environ.get("BHARATGEN_API_KEY", file_values.get("BHARATGEN_API_KEY") or "")
        base_url = os.environ.get(
            "BHARATGEN_BASE_URL", file_values.get("BHARATGEN_BASE_URL") or DEFAULT_BASE_URL
        )
        return cls(api_key, base_url.strip(), **options)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._http.close()

    def embed(self, texts: Sequence[str]) -> NDArray[np.float64]:
        """Return normalized rows in input order, including duplicate inputs."""
        if isinstance(texts, str) or any(
            not isinstance(text, str) or not text.strip() for text in texts
        ):
            raise ValueError("Embedding input must be a sequence of nonblank strings.")
        if len(texts) == 0:
            return np.empty((0, DIMENSION), dtype=np.float64)

        keys = [(MODEL, sha256(text.encode("utf-8")).digest()) for text in texts]
        resolved = {}
        with self._cache_lock:
            for key in keys:
                if key in self._cache:
                    resolved[key] = self._cache[key]
                    self._cache.move_to_end(key)
        unique_inputs = dict(zip(keys, texts, strict=True))
        missing = [(key, text) for key, text in unique_inputs.items() if key not in resolved]
        fresh = {}
        for start in range(0, len(missing), self._batch_size):
            batch = missing[start : start + self._batch_size]
            vectors = self._request_batch([text for _, text in batch])
            fresh.update((key, vector) for (key, _), vector in zip(batch, vectors, strict=True))

        if self._cache_size:
            with self._cache_lock:
                for key, vector in fresh.items():
                    self._cache[key] = vector.copy()
                    self._cache.move_to_end(key)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        resolved.update(fresh)
        return np.stack([resolved[key] for key in keys])

    def _request_batch(self, texts: list[str]) -> NDArray[np.float64]:
        backoff = 0.25
        for attempt in range(1, self._max_attempts + 1):
            started = monotonic()
            try:
                response = self._http.post(self._endpoint, json={"model": MODEL, "input": texts})
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                status = "transport error"
                retryable = True
            except httpx.RequestError:
                status = "request error"
                retryable = False
            else:
                status = response.status_code
                if response.is_success:
                    try:
                        payload = response.json()
                        vectors = _parse_embeddings(payload, len(texts))
                    except (ValueError, OverflowError):
                        logger.info(
                            "Param 2 embeddings inputs=%d status=%d invalid_response elapsed_ms=%.0f",
                            len(texts), status, (monotonic() - started) * 1000,
                        )
                        raise Param2UpstreamError(
                            "Param 2 returned an invalid embedding batch."
                        ) from None
                    logger.info(
                        "Param 2 embeddings inputs=%d status=%d elapsed_ms=%.0f usage=%s",
                        len(texts), status, (monotonic() - started) * 1000, _usage(payload),
                    )
                    return vectors
                retryable = status == 429 or 500 <= status <= 599

            logger.info(
                "Param 2 embeddings inputs=%d status=%s attempt=%d elapsed_ms=%.0f",
                len(texts), status, attempt, (monotonic() - started) * 1000,
            )
            if not retryable or attempt == self._max_attempts:
                break
            sleep(backoff)
            backoff = min(backoff * 2, 2)
        raise Param2UpstreamError(f"Param 2 request failed ({status}).")


def _parse_embeddings(payload: object, count: int) -> NDArray[np.float64]:
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list) or len(data) != count:
        raise ValueError("Unexpected embedding count.")
    ordered = np.empty((count, DIMENSION), dtype=np.float64)
    seen = set()
    for record in data:
        if not isinstance(record, dict):
            raise ValueError("Invalid embedding record.")
        index = record.get("index")
        if type(index) is not int or not 0 <= index < count or index in seen:
            raise ValueError("Invalid embedding index.")
        vector = record.get("embedding")
        if (
            not isinstance(vector, list)
            or len(vector) != DIMENSION
            or any(type(value) not in (int, float) for value in vector)
        ):
            raise ValueError("Invalid embedding dimension or value.")
        ordered[index] = vector
        seen.add(index)
    return normalize_rows(ordered)


def _usage(payload: dict) -> dict[str, int | float]:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return {}
    result = {}
    for field in ("prompt_tokens", "total_tokens", "cost"):
        value = usage.get(field)
        if type(value) is int or (type(value) is float and math.isfinite(value)):
            result[field] = value
    return result
