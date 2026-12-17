"""Preview the sentences that ArthGuard sends for alignment."""

import argparse
import sys
from pathlib import Path
from typing import Literal

from .ingestion import EmptyDocumentError, InputTooLargeError, segment_document


def _print_segments(text: str, prefix: Literal["s", "t"]) -> int:
    try:
        clauses = segment_document(text, prefix)
    except (EmptyDocumentError, InputTooLargeError) as exc:
        print(exc, file=sys.stderr)
        return 1

    side = "Source" if prefix == "s" else "Target"
    print(f"{side} segments ({len(clauses)})")
    for clause in clauses:
        label = f"{clause.id} [{clause.section}]" if clause.section else clause.id
        print(f"\n{label}\n{clause.text}")
    print()
    return 0


def _preview_stdin() -> int:
    if sys.stdin.isatty():
        print("Paste text, then enter /run on its own line. Enter /quit to exit.")

    lines = []
    status = 0
    for line in sys.stdin:
        command = line.rstrip("\r\n")
        if command == "/quit":
            break
        if command == "/run":
            status = _print_segments("".join(lines), "s")
            lines.clear()
        else:
            lines.append(line)
    else:
        if lines:
            return _print_segments("".join(lines), "s")
    return status


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Preview ArthGuard's sentence segments locally.",
        epilog="Run without files to paste text, or pipe text in through standard input.",
    )
    parser.add_argument("source", nargs="?", type=Path, help="UTF-8 source text file")
    parser.add_argument("target", nargs="?", type=Path, help="UTF-8 target text file")
    args = parser.parse_args()

    if args.source is None:
        return _preview_stdin()

    try:
        for path, prefix in ((args.source, "s"), (args.target, "t")):
            if path is None:
                continue
            with path.open(encoding="utf-8-sig", newline="") as document:
                if _print_segments(document.read(), prefix):
                    return 1
    except (OSError, UnicodeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
