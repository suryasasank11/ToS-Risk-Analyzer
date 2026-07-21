"""Shared fixtures. Anything reused across test modules lives here."""

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def clean_tos() -> str:
    """Low-risk, no-collection document. Nothing should be inflated to high."""
    return _read("clean_tos.txt")


@pytest.fixture
def legalese_tos() -> str:
    """Dense contract language. Risk is real but syntactically buried."""
    return _read("legalese_tos.txt")


@pytest.fixture
def adversarial_tos() -> str:
    """Friendly tone hiding a perpetual license + arbitration + class waiver."""
    return _read("sample_tos.txt")
