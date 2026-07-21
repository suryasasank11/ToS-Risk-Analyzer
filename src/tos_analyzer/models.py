"""Pydantic domain models: ToSRiskReport, Clause, RedFlag.

These models are the single source of truth for the analyzer's data shape.
In Phase 3 we hand their JSON Schema to Claude so the model is *constrained*
to produce exactly this structure; here we define it and add the semantic
rules Pydantic enforces on the way back in.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# --- Reusable enum-like types ------------------------------------------------
# Literal types compile to JSON-Schema "enum"s. Defining each once keeps every
# field that uses it in sync and gives the model a fixed vocabulary to pick from.
RiskLevel = Literal["low", "medium", "high"]

ClauseType = Literal[
    "data_collection",
    "data_sharing",
    "liability",
    "arbitration",
    "class_action_waiver",
    "auto_renewal",
    "content_license",
    "termination",
    "governing_law",
    "other",
]

# Minimum characters for a "non-trivial" justification on a high-severity flag.
_MIN_JUSTIFICATION_LEN = 15


class Clause(BaseModel):
    """A single notable clause pulled from the document."""

    type: ClauseType = Field(description="Which category of clause this is.")
    risk_level: RiskLevel = Field(
        description="How risky this clause is to the user: low, medium, or high."
    )
    plain_english_summary: str = Field(
        description="One or two sentences, in plain English, on what this clause "
        "means for the user. No legalese."
    )
    quote: str = Field(
        description="A short verbatim excerpt (~5-30 words) copied EXACTLY from the "
        "source document. Must appear word-for-word in the source text."
    )

    @field_validator("quote")
    @classmethod
    def _quote_not_empty(cls, v: str) -> str:
        # Single-field cleanup: strip surrounding whitespace, reject empties.
        v = v.strip()
        if not v:
            raise ValueError("clause quote must not be empty")
        return v


class RedFlag(BaseModel):
    """A specific concern worth surfacing prominently to the user."""

    issue: str = Field(
        description="Short label for the concern, e.g. 'Mandatory binding arbitration'."
    )
    severity: RiskLevel = Field(
        description="How serious this concern is: low, medium, or high."
    )
    justification: str = Field(
        description="Why this is a concern for the user. Required, and must be "
        "substantive for high-severity flags."
    )

    @model_validator(mode="after")
    def _high_severity_needs_justification(self) -> "RedFlag":
        # Cross-field rule: you may not assert a 'high' severity flag without real
        # reasoning. This is a *semantic* guard — the JSON can be perfectly shaped
        # and still fail here.
        if self.severity == "high" and len(self.justification.strip()) < _MIN_JUSTIFICATION_LEN:
            raise ValueError(
                "high-severity red flags require a non-trivial justification "
                f"(>= {_MIN_JUSTIFICATION_LEN} chars), got: {self.justification!r}"
            )
        return self


class ToSRiskReport(BaseModel):
    """The full structured risk report for one document."""

    service_name: str | None = Field(
        default=None,
        description="Name of the service/company the document belongs to, if stated.",
    )
    overall_risk: RiskLevel = Field(
        description="Overall risk level of the document for a typical user."
    )
    summary: str = Field(
        description="A plain-English TL;DR of the document's most important points."
    )
    clauses: list[Clause] = Field(
        description="Notable clauses extracted from the document."
    )
    data_shared: list[str] = Field(
        description="Concrete categories of user data collected or shared, e.g. "
        "'email address', 'location', 'browsing history'."
    )
    red_flags: list[RedFlag] = Field(
        description="The most important concerns, surfaced prominently."
    )
    disclaimer: Literal["Not legal advice"] = Field(
        default="Not legal advice",
        description="Constant disclaimer; always exactly 'Not legal advice'.",
    )