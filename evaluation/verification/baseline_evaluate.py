"""Y2.2 paired-clause baseline evaluation: Lexical & BharatGen Param 2 Embedding vs Deterministic Verifier.

Compares on the frozen 120-case synthetic dataset (evaluation/verification/dataset.json):
1. Unicode-aware token-level Jaccard similarity
2. Unicode-aware character 3-gram Jaccard similarity
3. BharatGen Param 2 Embedding cosine similarity (live API via BHARATGEN_API_KEY; pending if unavailable)
4. Existing deterministic verification engine (`verify_pair`) on the exact same eligible cases

Note: This is a paired-clause discrepancy detection experiment, NOT full-document alignment
or end-to-end hybrid evaluation. Full hybrid evaluation in results.json remains pending.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.verification.rules import verify_pair  # noqa: E402

PARAM2_ENDPOINT = "https://api-3cf4b59f.bharatgen.com/v1/embeddings"
PARAM2_MODEL = "param2-embedding"
DEFAULT_CACHE_DIR = _REPO_ROOT / ".cache" / "param2_embeddings"
FROZEN_DATASET_SHA256 = (
    "8abc0061d5fca9107ce910e996b8ce124ada3e8f9d37b67e2d0691fdeb360da5"
)

DISCREPANCY_TYPES = {
    "AMOUNT_MISMATCH",
    "DATE_MISMATCH",
    "NUMBER_MISMATCH",
    "ELIGIBILITY_MISMATCH",
}

_PUNCT_OR_SPACE_RE = re.compile(r"\s+")


def _safe_div(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return round(num / den, 4)


def normalize_unicode_lexical(text: str) -> str:
    """Normalize text via NFC while preserving Tamil combining marks and stripping punctuation."""
    nfc = unicodedata.normalize("NFC", text).casefold()
    kept: list[str] = []
    for ch in nfc:
        cat = unicodedata.category(ch)
        if cat[0] in {"L", "M", "N"}:
            kept.append(ch)
        else:
            kept.append(" ")
    return _PUNCT_OR_SPACE_RE.sub(" ", "".join(kept)).strip()


def tokenize_unicode_words(text: str) -> set[str]:
    """Split normalized text into Unicode word tokens preserving Tamil vowel/pulli clusters."""
    norm = normalize_unicode_lexical(text)
    if not norm:
        return set()
    return set(norm.split())


def extract_char_ngrams(text: str, n: int = 3) -> set[str]:
    """Extract Unicode character n-grams over normalized space-collapsed text."""
    norm = normalize_unicode_lexical(text)
    if not norm:
        return set()
    if len(norm) < n:
        return {norm}
    return {norm[i : i + n] for i in range(len(norm) - n + 1)}


def jaccard_similarity(set_a: set[str], set_b: set[str]) -> float:
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    return round(len(set_a & set_b) / len(set_a | set_b), 6)


def compute_lexical_scores(source_text: str, target_text: str) -> dict[str, float]:
    tok_sim = jaccard_similarity(
        tokenize_unicode_words(source_text),
        tokenize_unicode_words(target_text),
    )
    ngram_sim = jaccard_similarity(
        extract_char_ngrams(source_text, n=3),
        extract_char_ngrams(target_text, n=3),
    )
    return {
        "token_jaccard": tok_sim,
        "char_3gram_jaccard": ngram_sim,
    }


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if len(vec_a) != len(vec_b) or not vec_a:
        raise ValueError("Embedding vectors must be non-empty and equal dimension.")
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 0.0 or norm_b <= 0.0:
        raise ValueError("Embedding vectors must have nonzero norm.")
    sim = dot / (norm_a * norm_b)
    # Clamp tiny floating-point overshoot beyond [-1, 1]
    return max(-1.0, min(1.0, sim))


def _validate_embedding_vector(vec: Any, expected_dim: int | None) -> list[float]:
    if not isinstance(vec, list) or not vec:
        raise ValueError("Embedding vector is missing or empty.")
    if expected_dim is not None and len(vec) != expected_dim:
        raise ValueError(
            f"Inconsistent embedding dimension: got {len(vec)}, expected {expected_dim}."
        )
    floats: list[float] = []
    sq_sum = 0.0
    for val in vec:
        if not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ValueError("Non-finite value encountered in embedding vector.")
        fval = float(val)
        floats.append(fval)
        sq_sum += fval * fval
    if sq_sum <= 0.0:
        raise ValueError("Zero-norm embedding vector returned.")
    return floats


def _cache_path(cache_dir: Path, text: str) -> Path:
    digest = hashlib.sha256(f"{PARAM2_MODEL}\0{text}".encode("utf-8")).hexdigest()
    return cache_dir / f"{digest}.json"


_SECRET_REDACT_RE = re.compile(
    r"(?:sk-[A-Za-z0-9_*-]+|Bearer\s+\S+|Received=\S+)", re.IGNORECASE
)


def _sanitize_api_key(raw_key: str) -> str:
    """Strip accidental quotes or 'Bearer ' prefix without logging the secret."""
    cleaned = raw_key.strip().strip('"').strip("'")
    if cleaned.lower().startswith("bearer "):
        cleaned = cleaned[7:].strip()
    return cleaned


def _sanitize_http_error_body(raw_body: str) -> str:
    compact = " ".join(raw_body.split())
    redacted = _SECRET_REDACT_RE.sub("[REDACTED]", compact)
    return redacted[:220]


def fetch_param2_embeddings(
    unique_texts: list[str],
    *,
    api_key: str,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    batch_size: int = 16,
    timeout_s: float = 30.0,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Fetch and cache embeddings from BharatGen Param 2 API with strict validation.

    Never prints, logs, or stores the API key.
    """
    clean_key = _sanitize_api_key(api_key)
    cache_dir.mkdir(parents=True, exist_ok=True)
    vectors: dict[str, list[float]] = {}
    to_fetch: list[str] = []
    expected_dim: int | None = None
    cache_hits = 0

    for text in unique_texts:
        cpath = _cache_path(cache_dir, text)
        if cpath.exists():
            try:
                cached = json.loads(cpath.read_text(encoding="utf-8"))
                vec = _validate_embedding_vector(cached.get("embedding"), expected_dim)
                expected_dim = len(vec)
                vectors[text] = vec
                cache_hits += 1
                continue
            except Exception:
                pass
        to_fetch.append(text)

    requests_attempted = 0
    requests_succeeded = 0
    total_tokens = 0
    failures: list[str] = []

    for start in range(0, len(to_fetch), batch_size):
        batch = to_fetch[start : start + batch_size]
        payload = json.dumps(
            {"model": PARAM2_MODEL, "input": batch}, ensure_ascii=False
        ).encode("utf-8")

        last_err: str | None = None
        batch_done = False

        for attempt in range(max_retries + 1):
            requests_attempted += 1
            req = urllib.request.Request(
                PARAM2_ENDPOINT,
                data=payload,
                method="POST",
                headers={
                    "Authorization": f"Bearer {clean_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "ArthGuard-Eval/2.0 (Python)",
                },
            )
            retry_delay = min(8.0, 1.5 * (2**attempt))
            try:
                with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                    status = getattr(resp, "status", 200)
                    body = json.loads(resp.read().decode("utf-8"))
                if status != 200:
                    raise RuntimeError(f"Unexpected HTTP status {status}")

                data = body.get("data")
                if not isinstance(data, list) or len(data) != len(batch):
                    raise ValueError(
                        f"Expected {len(batch)} embeddings, received {len(data) if isinstance(data, list) else 'invalid'}."
                    )

                ordered = sorted(data, key=lambda item: item["index"])
                if [item.get("index") for item in ordered] != list(range(len(batch))):
                    raise ValueError("Returned embedding indices do not match input order.")

                for text, item in zip(batch, ordered):
                    vec = _validate_embedding_vector(
                        item.get("embedding"), expected_dim
                    )
                    expected_dim = len(vec)
                    vectors[text] = vec
                    _cache_path(cache_dir, text).write_text(
                        json.dumps({"model": PARAM2_MODEL, "embedding": vec}),
                        encoding="utf-8",
                    )

                usage = body.get("usage") or {}
                if isinstance(usage.get("total_tokens"), int):
                    total_tokens += usage["total_tokens"]
                elif isinstance(usage.get("prompt_tokens"), int):
                    total_tokens += usage["prompt_tokens"]

                requests_succeeded += 1
                batch_done = True
                if start + batch_size < len(to_fetch):
                    time.sleep(0.2)
                break
            except urllib.error.HTTPError as exc:
                err_body = ""
                try:
                    err_body = _sanitize_http_error_body(
                        exc.read().decode("utf-8", errors="replace")
                    )
                except Exception:
                    pass
                last_err = (
                    f"HTTP {exc.code}: {exc.reason}"
                    + (f" ({err_body})" if err_body else "")
                )
                if exc.code == 429:
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    if retry_after and retry_after.isdigit():
                        retry_delay = min(30.0, float(retry_after))
                elif exc.code in {400, 401, 403, 404, 422}:
                    break  # non-retryable client/auth error
            except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as exc:
                last_err = str(exc)

            if attempt < max_retries:
                time.sleep(retry_delay)

        if not batch_done:
            failures.append(
                f"Batch {start // batch_size + 1} failed: {last_err or 'unknown error'}"
            )
            break

    return {
        "status": "completed" if len(vectors) == len(unique_texts) and not failures else "incomplete",
        "unique_texts_total": len(unique_texts),
        "vectors_resolved": len(vectors),
        "cache_hits": cache_hits,
        "requests_attempted": requests_attempted,
        "requests_succeeded": requests_succeeded,
        "total_tokens_used": total_tokens,
        "embedding_dimension": expected_dim,
        "failures": failures,
        "vectors": vectors,
    }


def is_positive_discrepancy(case: dict[str, Any]) -> bool:
    expected = case.get("expected_finding_types") or []
    return any(t in DISCREPANCY_TYPES for t in expected)


def _eval_binary_predictions(
    cases: list[dict[str, Any]],
    preds: list[bool],
) -> dict[str, Any]:
    tp = tn = fp = fn = 0
    for case, pred in zip(cases, preds):
        actual = is_positive_discrepancy(case)
        if actual and pred:
            tp += 1
        elif not actual and not pred:
            tn += 1
        elif not actual and pred:
            fp += 1
        elif actual and not pred:
            fn += 1

    total = len(cases)
    assert tp + tn + fp + fn == total
    neg_total = tn + fp
    pos_total = tp + fn

    raw_precision = (tp / (tp + fp)) if (tp + fp) > 0 else None
    raw_recall = (tp / pos_total) if pos_total > 0 else None
    raw_specificity = (tn / neg_total) if neg_total > 0 else None

    if (
        raw_precision is None
        or raw_recall is None
        or (raw_precision + raw_recall) == 0
    ):
        raw_f1 = 0.0 if (tp + fp + fn) > 0 else None
    else:
        raw_f1 = 2.0 * raw_precision * raw_recall / (raw_precision + raw_recall)

    raw_balanced_acc = (
        (raw_recall + raw_specificity) / 2.0
        if (raw_recall is not None and raw_specificity is not None)
        else None
    )

    return {
        "sample_count": total,
        "positive_count": pos_total,
        "negative_count": neg_total,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": round(raw_precision, 4) if raw_precision is not None else None,
        "recall": round(raw_recall, 4) if raw_recall is not None else None,
        "specificity": round(raw_specificity, 4) if raw_specificity is not None else None,
        "f1": round(raw_f1, 4) if raw_f1 is not None else None,
        "binary_accuracy": _safe_div(tp + tn, total),
        "balanced_accuracy": round(raw_balanced_acc, 4)
        if raw_balanced_acc is not None
        else None,
        "equivalent_pair_fp_rate": _safe_div(fp, neg_total),
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
    }


def tune_threshold_on_calibration(
    calibration_cases: list[dict[str, Any]],
    scores_by_id: dict[str, float],
) -> dict[str, Any]:
    """Deterministically select low-similarity threshold exclusively on calibration cases.

    Rule: predict discrepancy when similarity < threshold.
    Tie-breaking order:
      1. Highest calibration F1
      2. Highest calibration binary accuracy
      3. Lowest equivalent-pair FP rate
      4. Median threshold among remaining tied candidates
    """
    eligible = [c for c in calibration_cases if not c.get("is_ambiguous", False)]
    assert all(c.get("split") == "calibration" for c in eligible)

    vals = sorted({float(scores_by_id[c["case_id"]]) for c in eligible})
    candidates: list[float] = [round(max(0.0, vals[0] - 1e-4), 6)]
    for i in range(len(vals) - 1):
        candidates.append(round((vals[i] + vals[i + 1]) / 2.0, 6))
    candidates.append(round(min(1.0001, vals[-1] + 1e-4), 6))

    ranked: list[tuple[tuple[float, float, float], float, dict[str, Any]]] = []
    for thr in candidates:
        preds = [float(scores_by_id[c["case_id"]]) < thr for c in eligible]
        metrics = _eval_binary_predictions(eligible, preds)
        f1 = metrics["f1"] if metrics["f1"] is not None else 0.0
        acc = metrics["binary_accuracy"] if metrics["binary_accuracy"] is not None else 0.0
        fp_rate = (
            metrics["equivalent_pair_fp_rate"]
            if metrics["equivalent_pair_fp_rate"] is not None
            else 1.0
        )
        ranked.append(((f1, acc, -fp_rate), thr, metrics))

    best_key = max(item[0] for item in ranked)
    tied = [item for item in ranked if item[0] == best_key]
    chosen_idx = len(tied) // 2
    _, selected_threshold, cal_metrics = tied[chosen_idx]

    return {
        "selected_threshold": selected_threshold,
        "tied_optimal_count": len(tied),
        "calibration_metrics": cal_metrics,
        "tie_breaking_rule": "max(F1) -> max(binary_accuracy) -> min(equiv_fp_rate) -> median_threshold",
    }


def evaluate_method_on_split(
    split_cases: list[dict[str, Any]],
    predict_fn: Any,
) -> dict[str, Any]:
    """Compute overall, category-wise, same-lang vs cross-lang, and ambiguous stats."""
    non_ambig = [c for c in split_cases if not c.get("is_ambiguous", False)]
    ambig = [c for c in split_cases if c.get("is_ambiguous", False)]

    preds = [bool(predict_fn(c)) for c in non_ambig]
    overall = _eval_binary_predictions(non_ambig, preds)

    # Category-wise detection / pass rates
    categories: dict[str, Any] = {}
    for cat in ("amount", "date", "number", "eligibility", "equivalent"):
        cat_indices = [i for i, c in enumerate(non_ambig) if c["category"] == cat]
        cat_cases = [non_ambig[i] for i in cat_indices]
        cat_preds = [preds[i] for i in cat_indices]
        if cat == "equivalent":
            fp_count = sum(1 for p in cat_preds if p)
            categories[cat] = {
                "sample_count": len(cat_cases),
                "true_negative_count": len(cat_cases) - fp_count,
                "false_positive_count": fp_count,
                "false_positive_rate": _safe_div(fp_count, len(cat_cases)),
            }
        else:
            tp_count = sum(1 for p in cat_preds if p)
            categories[cat] = {
                "sample_count": len(cat_cases),
                "detected_count": tp_count,
                "missed_count": len(cat_cases) - tp_count,
                "detection_rate": _safe_div(tp_count, len(cat_cases)),
            }

    # Same-language vs Cross-language subgroups
    same_idx = [
        i
        for i, c in enumerate(non_ambig)
        if c["source_language"] == c["target_language"]
    ]
    cross_idx = [
        i
        for i, c in enumerate(non_ambig)
        if c["source_language"] != c["target_language"]
    ]
    same_lang = _eval_binary_predictions(
        [non_ambig[i] for i in same_idx], [preds[i] for i in same_idx]
    )
    cross_lang = _eval_binary_predictions(
        [non_ambig[i] for i in cross_idx], [preds[i] for i in cross_idx]
    )

    # Ambiguous cases tracked separately
    ambig_preds = [bool(predict_fn(c)) for c in ambig]
    categories["ambiguous"] = {
        "sample_count": len(ambig),
        "predicted_low_similarity_or_discrepancy": sum(1 for p in ambig_preds if p),
    }

    return {
        "overall": overall,
        "categories": categories,
        "same_language": same_lang,
        "cross_language": cross_lang,
    }


def compute_similarity_distributions(
    cases: list[dict[str, Any]],
    scores_by_id: dict[str, float],
) -> dict[str, Any]:
    """Compute mean, median, min, max, and count per dataset category."""
    groups: dict[str, list[float]] = {
        "equivalent": [],
        "amount": [],
        "date": [],
        "number": [],
        "eligibility": [],
        "ambiguous": [],
        "all_discrepancies": [],
    }
    for case in cases:
        val = float(scores_by_id[case["case_id"]])
        cat = case["category"]
        if cat in groups:
            groups[cat].append(val)
        if cat in {"amount", "date", "number", "eligibility"}:
            groups["all_discrepancies"].append(val)

    summary: dict[str, Any] = {}
    for name, vals in groups.items():
        if not vals:
            summary[name] = {
                "count": 0,
                "mean": None,
                "median": None,
                "min": None,
                "max": None,
            }
        else:
            summary[name] = {
                "count": len(vals),
                "mean": round(statistics.mean(vals), 5),
                "median": round(statistics.median(vals), 5),
                "min": round(min(vals), 5),
                "max": round(max(vals), 5),
            }
    return summary


def run_baseline_evaluation(
    dataset_path: Path,
    *,
    output_dir: Path,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    from_scores_file: Path | None = None,
) -> dict[str, Any]:
    raw_bytes = dataset_path.read_bytes()
    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha256 != FROZEN_DATASET_SHA256:
        raise ValueError(
            f"Frozen dataset checksum mismatch: {actual_sha256} != {FROZEN_DATASET_SHA256}"
        )

    cases: list[dict[str, Any]] = json.loads(raw_bytes.decode("utf-8"))
    cal_cases = [c for c in cases if c["split"] == "calibration"]
    held_cases = [c for c in cases if c["split"] == "held_out"]
    assert len(cases) == 120 and len(cal_cases) == 30 and len(held_cases) == 90

    # 1. Lexical similarity scores
    token_scores: dict[str, float] = {}
    ngram_scores: dict[str, float] = {}
    for case in cases:
        lex = compute_lexical_scores(case["source_text"], case["target_text"])
        token_scores[case["case_id"]] = lex["token_jaccard"]
        ngram_scores[case["case_id"]] = lex["char_3gram_jaccard"]

    # 2. BharatGen Param 2 embeddings (reuse saved scores when --from-scores-file given)
    param2_meta: dict[str, Any]
    param2_scores: dict[str, float] | None = None

    if from_scores_file is not None:
        saved_scores = json.loads(from_scores_file.read_text(encoding="utf-8"))
        param2_scores = {
            row["case_id"]: float(row["param2_cosine_similarity"])
            for row in saved_scores
            if row.get("param2_cosine_similarity") is not None
        }
        if len(param2_scores) != len(cases):
            raise ValueError(
                f"Expected 120 Param 2 scores in {from_scores_file}, found {len(param2_scores)}."
            )
        prev_results_path = output_dir / "baseline_results.json"
        if prev_results_path.exists():
            prev_res = json.loads(prev_results_path.read_text(encoding="utf-8"))
            param2_meta = prev_res.get("param2_execution", {})
        else:
            param2_meta = {
                "status": "completed",
                "unique_texts_total": 240,
                "vectors_resolved": 240,
            }
    else:
        api_key = os.environ.get("BHARATGEN_API_KEY", "").strip()
        unique_texts = sorted(
            {c["source_text"] for c in cases} | {c["target_text"] for c in cases}
        )

        if not api_key:
            param2_meta = {
                "status": "pending_api_key",
                "reason": "BHARATGEN_API_KEY environment variable is not set.",
                "unique_texts_total": len(unique_texts),
                "vectors_resolved": 0,
                "requests_attempted": 0,
                "requests_succeeded": 0,
                "total_tokens_used": 0,
                "embedding_dimension": None,
                "failures": [],
            }
        else:
            fetch_res = fetch_param2_embeddings(
                unique_texts, api_key=api_key, cache_dir=cache_dir
            )
            vectors = fetch_res.pop("vectors")
            param2_meta = fetch_res
            if fetch_res["status"] == "completed":
                param2_scores = {}
                for case in cases:
                    sim = cosine_similarity(
                        vectors[case["source_text"]], vectors[case["target_text"]]
                    )
                    param2_scores[case["case_id"]] = round(sim, 6)

    # 3. Deterministic verifier predictions on the exact same eligible cases
    det_findings_map: dict[str, list[dict[str, Any]]] = {}
    det_discrepancy_pred: dict[str, bool] = {}
    det_review_pred: dict[str, bool] = {}
    for case in cases:
        findings = verify_pair(
            case["source_text"],
            case["target_text"],
            case["source_language"],
            case["target_language"],
        )
        det_findings_map[case["case_id"]] = findings
        det_discrepancy_pred[case["case_id"]] = any(
            f["type"] in DISCREPANCY_TYPES for f in findings
        )
        det_review_pred[case["case_id"]] = any(
            f["type"] == "REVIEW_REQUIRED" for f in findings
        )

    # 4. Tune lexical & Param 2 thresholds strictly on calibration split
    tok_cal_tune = tune_threshold_on_calibration(cal_cases, token_scores)
    ngram_cal_tune = tune_threshold_on_calibration(cal_cases, ngram_scores)
    tok_thr = tok_cal_tune["selected_threshold"]
    ngram_thr = ngram_cal_tune["selected_threshold"]

    baselines_report: dict[str, Any] = {
        "always_predict_discrepancy": {
            "status": "completed",
            "selected_threshold": None,
            "note": "Trivial majority-class baseline predicting discrepancy (True) on every pair.",
            "calibration": evaluate_method_on_split(cal_cases, lambda _c: True),
            "held_out": evaluate_method_on_split(held_cases, lambda _c: True),
        },
        "lexical_token_jaccard": {
            "status": "completed",
            "selected_threshold": tok_thr,
            "threshold_selection": tok_cal_tune,
            "calibration": evaluate_method_on_split(
                cal_cases, lambda c: token_scores[c["case_id"]] < tok_thr
            ),
            "held_out": evaluate_method_on_split(
                held_cases, lambda c: token_scores[c["case_id"]] < tok_thr
            ),
            "distributions": compute_similarity_distributions(cases, token_scores),
        },
        "lexical_char_3gram": {
            "status": "completed",
            "selected_threshold": ngram_thr,
            "threshold_selection": ngram_cal_tune,
            "calibration": evaluate_method_on_split(
                cal_cases, lambda c: ngram_scores[c["case_id"]] < ngram_thr
            ),
            "held_out": evaluate_method_on_split(
                held_cases, lambda c: ngram_scores[c["case_id"]] < ngram_thr
            ),
            "distributions": compute_similarity_distributions(cases, ngram_scores),
        },
        "deterministic_verifier": {
            "status": "completed",
            "selected_threshold": None,
            "note": "Evaluated on the same binary discrepancy task (REVIEW_REQUIRED excluded from positive discrepancy predictions and tracked separately).",
            "calibration": evaluate_method_on_split(
                cal_cases, lambda c: det_discrepancy_pred[c["case_id"]]
            ),
            "held_out": evaluate_method_on_split(
                held_cases, lambda c: det_discrepancy_pred[c["case_id"]]
            ),
            "review_required_counts": {
                "calibration_ambiguous_detected": sum(
                    1
                    for c in cal_cases
                    if c["is_ambiguous"] and det_review_pred[c["case_id"]]
                ),
                "held_out_ambiguous_detected": sum(
                    1
                    for c in held_cases
                    if c["is_ambiguous"] and det_review_pred[c["case_id"]]
                ),
                "calibration_non_ambig_review_flags": sum(
                    1
                    for c in cal_cases
                    if not c["is_ambiguous"] and det_review_pred[c["case_id"]]
                ),
                "held_out_non_ambig_review_flags": sum(
                    1
                    for c in held_cases
                    if not c["is_ambiguous"] and det_review_pred[c["case_id"]]
                ),
            },
        },
    }

    if param2_scores is not None:
        p2_cal_tune = tune_threshold_on_calibration(cal_cases, param2_scores)
        p2_thr = p2_cal_tune["selected_threshold"]
        baselines_report["param2_embedding_only"] = {
            "status": "completed",
            "selected_threshold": p2_thr,
            "threshold_selection": p2_cal_tune,
            "calibration": evaluate_method_on_split(
                cal_cases, lambda c: param2_scores[c["case_id"]] < p2_thr
            ),
            "held_out": evaluate_method_on_split(
                held_cases, lambda c: param2_scores[c["case_id"]] < p2_thr
            ),
            "distributions": {
                "all_cases": compute_similarity_distributions(cases, param2_scores),
                "held_out_only": compute_similarity_distributions(
                    held_cases, param2_scores
                ),
            },
        }
    else:
        p2_thr = None
        baselines_report["param2_embedding_only"] = {
            "status": param2_meta["status"],
            "reason": param2_meta.get("reason")
            or "; ".join(param2_meta.get("failures", [])),
            "selected_threshold": None,
            "calibration": None,
            "held_out": None,
            "distributions": None,
        }

    # 5. Write per-case scores & predictions
    scores_rows: list[dict[str, Any]] = []
    outputs_rows: list[dict[str, Any]] = []

    for case in cases:
        cid = case["case_id"]
        actual_pos = is_positive_discrepancy(case)
        tok_sim = token_scores[cid]
        ng_sim = ngram_scores[cid]
        p2_sim = param2_scores[cid] if param2_scores is not None else None

        scores_rows.append(
            {
                "case_id": cid,
                "split": case["split"],
                "category": case["category"],
                "source_language": case["source_language"],
                "target_language": case["target_language"],
                "is_ambiguous": case["is_ambiguous"],
                "expected_discrepancy": actual_pos,
                "token_jaccard_similarity": tok_sim,
                "char_3gram_similarity": ng_sim,
                "param2_cosine_similarity": p2_sim,
            }
        )

        outputs_rows.append(
            {
                "case_id": cid,
                "split": case["split"],
                "category": case["category"],
                "source_language": case["source_language"],
                "target_language": case["target_language"],
                "source_text": case["source_text"],
                "target_text": case["target_text"],
                "is_ambiguous": case["is_ambiguous"],
                "expected_discrepancy": actual_pos,
                "expected_finding_types": case["expected_finding_types"],
                "scores": {
                    "token_jaccard": tok_sim,
                    "char_3gram": ng_sim,
                    "param2_cosine": p2_sim,
                },
                "predictions": {
                    "always_predict_discrepancy": True,
                    "lexical_token_jaccard": tok_sim < tok_thr,
                    "lexical_char_3gram": ng_sim < ngram_thr,
                    "param2_embedding_only": (p2_sim < p2_thr)
                    if (p2_sim is not None and p2_thr is not None)
                    else None,
                    "deterministic_verifier_discrepancy": det_discrepancy_pred[cid],
                    "deterministic_verifier_review_required": det_review_pred[cid],
                },
                "deterministic_findings": det_findings_map[cid],
            }
        )

    results_payload = {
        "experiment_scope": "y2_2_paired_clause_discrepancy_baselines",
        "note": (
            "Paired-clause discrepancy comparison on frozen 120-case synthetic dataset. "
            "Not a full-document alignment or end-to-end hybrid evaluation."
        ),
        "dataset_sha256": actual_sha256,
        "sample_counts": {
            "total_cases": len(cases),
            "calibration_total": len(cal_cases),
            "calibration_non_ambiguous": sum(
                1 for c in cal_cases if not c["is_ambiguous"]
            ),
            "calibration_ambiguous": sum(1 for c in cal_cases if c["is_ambiguous"]),
            "held_out_total": len(held_cases),
            "held_out_non_ambiguous": sum(
                1 for c in held_cases if not c["is_ambiguous"]
            ),
            "held_out_ambiguous": sum(1 for c in held_cases if c["is_ambiguous"]),
        },
        "param2_execution": param2_meta,
        "baselines": baselines_report,
        "limitations": [
            "All 120 cases are synthetic; Tamil pairs carry bilingual_review_status='pending_manual_tamil_review'.",
            "Paired-clause discrepancy classification does not measure upstream sentence segmentation or 1-to-1 Hungarian alignment errors.",
            "End-to-end hybrid evaluation in evaluation/verification/results.json remains pending.",
        ],
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "baseline_scores.json").write_text(
        json.dumps(scores_rows, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (output_dir / "baseline_outputs.json").write_text(
        json.dumps(outputs_rows, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (output_dir / "baseline_results.json").write_text(
        json.dumps(results_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return results_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ArthGuard Y2.2 Lexical & Param 2 Baseline Evaluator"
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).with_name("dataset.json"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent,
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
    )
    parser.add_argument(
        "--from-scores-file",
        type=Path,
        default=None,
        help="Recompute metrics offline from an existing baseline_scores.json without making API calls.",
    )
    args = parser.parse_args(argv)

    res = run_baseline_evaluation(
        args.dataset,
        output_dir=args.output_dir,
        cache_dir=args.cache_dir,
        from_scores_file=args.from_scores_file,
    )
    p2_status = res["param2_execution"]["status"]
    print(
        f"Baseline evaluation complete. Param 2 status: {p2_status}. "
        f"Outputs written to {args.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
