"""CLI: analyze a ToS document from a file path or stdin.

Usage:
    python -m tos_analyzer.cli path/to/tos.txt
    python -m tos_analyzer.cli < tos.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

from .extract import analyze_document


def main() -> None:
    if len(sys.argv) > 1:
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        text = sys.stdin.read()

    if not text.strip():
        sys.exit("No input. Pass a file path or pipe text via stdin.")

    report = analyze_document(text)
    print(report.model_dump_json(indent=2))


if __name__ == "__main__":
    main()