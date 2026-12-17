"""Run from backend with python -m app.semantic.smoke --live."""

import argparse
import logging
import sys
from time import monotonic

import numpy as np

from .alignment import cosine_matrix
from .param2 import Param2Client, Param2ConfigError, Param2UpstreamError


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a small live Param 2 batch with synthetic text.")
    parser.add_argument("--live", action="store_true", help="Send the batch to the configured API.")
    if not parser.parse_args().live:
        print("Skipped. Pass --live to make the provider request.")
        return 0

    logging.basicConfig(level=logging.WARNING)
    logging.getLogger(Param2Client.__module__).setLevel(logging.INFO)
    texts = [
        "The application deadline is January 31.",
        "விண்ணப்பிக்க கடைசி நாள் ஜனவரி 31.",
        "The weather is pleasant today.",
    ]
    try:
        with Param2Client.from_env() as client:
            started = monotonic()
            vectors = client.embed(texts)
            elapsed_ms = (monotonic() - started) * 1000
    except (Param2ConfigError, Param2UpstreamError) as exc:
        print(f"Param 2 smoke failed. {exc}", file=sys.stderr)
        return 1

    scores = cosine_matrix(vectors[:1], vectors[1:])
    norm_error = np.max(np.abs(np.linalg.norm(vectors, axis=1) - 1))
    print(f"Received {vectors.shape[0]} vectors of dimension {vectors.shape[1]} in {elapsed_ms:.0f} ms.")
    print(f"Maximum unit-norm error {norm_error:.2e}.")
    print(f"Cosine scores are {scores[0, 0]:.5f} for English–Tamil and {scores[0, 1]:.5f} for English–weather.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
