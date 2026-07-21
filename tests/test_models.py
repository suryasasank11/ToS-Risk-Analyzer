"""Schema tests — the semantic rules constrained decoding cannot enforce."""

import pytest
from pydantic import ValidationError

from tos_analyzer.models import Clause, RedFlag


def test_high_severity_requires_real_justification():
    """Protects against: the model asserting 'high' risk with no reasoning.

    Note this JSON is perfectly SHAPED — only our validator catches it.
    """
    with pytest.raises(ValidationError):
        RedFlag(issue="Arbitration", severity="high", justification="bad")


def test_low_severity_tolerates_short_justification():
    """The rule is scoped to high severity only; don't over-enforce."""
    flag = RedFlag(issue="Governing law", severity="low", justification="Standard.")
    assert flag.severity == "low"


def test_empty_quote_rejected():
    with pytest.raises(ValidationError):
        Clause(type="other", risk_level="low", plain_english_summary="x", quote="   ")


def test_invalid_enum_rejected():
    """Protects against: enum-casing drift, e.g. 'High' instead of 'high'."""
    with pytest.raises(ValidationError):
        RedFlag(issue="x", severity="High", justification="A sufficiently long reason.")
