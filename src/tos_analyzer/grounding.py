"""Grounding check: verify each extracted quote exists in the source document.

Constrained decoding guarantees the JSON's *shape*; it says nothing about whether
the content is *true to the source*. A hallucinated clause can be perfectly
schema-valid. This module is the separate, second gate that catches that — and
it's pure (no network), so it can be unit-tested in isolation.
"""

from __future__ import annotations

import re
import unicodedata

from .models import Clause, ToSRiskReport

# Typography the model tends to "tidy up" — fold these so grounding compares
# CONTENT, not punctuation style.
_TIDY = str.maketrans(
    {
        "\u2018": "'", "\u2019": "'",   # curly single quotes
        "\u201c": '"', "\u201d": '"',   # curly double quotes
        "\u2013": "-", "\u2014": "-",   # en / em dash
    }
)


def _normalize(text: str) -> str:
    """Fold away differences that don't change meaning.

    We deliberately stop here: case, whitespace, and quote/dash style only.
    We do NOT strip punctuation or digits — those carry meaning in legal text,
    and erasing them would let a paraphrase sneak past as 'grounded'.
    """
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_TIDY)
    text = text.casefold()
    text = re.sub(r"\s+", " ", text)  # collapse any whitespace run to one space
    return text.strip()


def find_ungrounded(report: ToSRiskReport, source: str) -> list[Clause]:
    """Return the clauses whose `quote` does NOT appear in the source document."""
    haystack = _normalize(source)
    return [c for c in report.clauses if _normalize(c.quote) not in haystack]


def drop_ungrounded(report: ToSRiskReport, source: str) -> tuple[ToSRiskReport, list[str]]:
    """Remove ungrounded clauses from the report. Returns (clean_report, dropped_quotes)."""
    bad = find_ungrounded(report, source)
    bad_quotes = [c.quote for c in bad]
    report.clauses = [c for c in report.clauses if c not in bad]
    return report, bad_quotes