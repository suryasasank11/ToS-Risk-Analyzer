"""Live tests — real API calls. Deselected by default; run with: pytest -m live

These assert PROPERTIES, never exact strings. An LLM's wording varies run to run;
its judgment shouldn't.
"""

import pytest

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def analyze():
    from tos_analyzer.extract import analyze_document
    return analyze_document


def test_adversarial_doc_is_flagged_high(analyze, adversarial_tos):
    """Protects against: friendly tone fooling the model into a low rating."""
    report = analyze(adversarial_tos)
    assert report.overall_risk == "high"
    types = {c.type for c in report.clauses}
    assert "arbitration" in types or "class_action_waiver" in types
    assert any(f.severity == "high" for f in report.red_flags)


def test_every_quote_is_grounded(analyze, legalese_tos):
    """Protects against: hallucination surviving the retry loop end-to-end."""
    from tos_analyzer.grounding import find_ungrounded

    report = analyze(legalese_tos)
    assert find_ungrounded(report, legalese_tos) == []


def test_clean_doc_not_inflated(analyze, clean_tos):
    """Protects against: alarmism — the model crying wolf on a benign document."""
    report = analyze(clean_tos)
    assert report.overall_risk in ("low", "medium")
    assert not any(f.severity == "high" for f in report.red_flags)
