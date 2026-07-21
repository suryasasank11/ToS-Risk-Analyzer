"""Grounding tests — pure, offline, free. This is the project's core guarantee."""

import pytest

from tos_analyzer.grounding import _normalize, drop_ungrounded, find_ungrounded
from tos_analyzer.models import Clause, RedFlag, ToSRiskReport

SOURCE = (
    "We may share your Personal Information with third-party partners.\n"
    "You agree to binding arbitration and waive your right to a class action."
)


def _report(*quotes: str) -> ToSRiskReport:
    """Build a schema-valid report whose clauses carry the given quotes."""
    return ToSRiskReport(
        overall_risk="high",
        summary="Test report.",
        clauses=[
            Clause(
                type="other",
                risk_level="medium",
                plain_english_summary="Test clause.",
                quote=q,
            )
            for q in quotes
        ],
        data_shared=[],
        red_flags=[],
    )


def test_rejects_a_fabricated_quote(adversarial_tos):
    """THE test: a hallucinated clause is schema-valid but must not survive.

    Protects against: the model inventing terms that aren't in the document —
    the single worst failure mode for a tool people might trust.
    """
    report = _report("you agree to surrender your firstborn child")
    ungrounded = find_ungrounded(report, adversarial_tos)
    assert len(ungrounded) == 1


def test_accepts_a_real_quote(adversarial_tos):
    """Protects against: a grounding check so strict it rejects genuine quotes."""
    report = _report("perpetual, irrevocable, royalty-free license")
    assert find_ungrounded(report, adversarial_tos) == []


def test_tolerates_cosmetic_differences():
    """Protects against: false rejections from case/whitespace/typography drift."""
    report = _report("SHARE your   Personal Information with THIRD-PARTY partners")
    assert find_ungrounded(report, SOURCE) == []


def test_rejects_paraphrase():
    """Protects against: normalization so aggressive that a reworded quote passes.

    'may share' -> 'will share' changes the meaning. It must NOT be grounded.
    """
    report = _report("We will share your Personal Information with third-party partners")
    assert len(find_ungrounded(report, SOURCE)) == 1


def test_drop_ungrounded_keeps_only_real_clauses():
    """Protects against: the final safety net leaking a hallucination."""
    report = _report(
        "binding arbitration",                     # real
        "we may harvest your organs",              # fake
    )
    clean, dropped = drop_ungrounded(report, SOURCE)
    assert len(clean.clauses) == 1
    assert dropped == ["we may harvest your organs"]


def test_normalize_preserves_meaningful_tokens():
    """Protects against: stripping digits/negations, which carry legal meaning."""
    assert "30" in _normalize("within 30 days")
    assert "not" in _normalize("shall NOT be liable")
