"""LLM extraction via Claude structured outputs, with a grounding-driven retry loop.

Flow: call the model -> validate the shape -> check every quote against the
source -> if any are ungrounded, feed them back and retry -> as a final safety
net, drop whatever stays ungrounded so a hallucinated clause can never escape.
"""

from __future__ import annotations

import logging
import os

import anthropic
from dotenv import load_dotenv

from .grounding import drop_ungrounded, find_ungrounded
from .models import Clause, ToSRiskReport

load_dotenv()
logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = (
    "You analyze Terms-of-Service and privacy policies for non-lawyer users. "
    "Your report must be grounded, calibrated, and complete.\n\n"
    "GROUNDING — the quote field:\n"
    "For each clause, first locate the exact sentence in the source, then copy a "
    "contiguous 5-30 word span from it, character-for-character, into `quote`. Do "
    "not fix typos, change punctuation, or paraphrase. If you cannot point to a "
    "specific passage, the clause does not exist — omit it.\n\n"
    "CALIBRATION — risk levels:\n"
    "high = user gives up a major legal right or control (binding arbitration, "
    "class-action waiver, broad perpetual content license, unilateral terms changes, "
    "sale of personal data). medium = meaningful but common terms (auto-renewal, data "
    "sharing with partners, termination at discretion). low = standard boilerplate "
    "(governing law, ordinary limitation of liability). Do not inflate boilerplate. "
    "overall_risk reflects the worst clauses, not the average.\n\n"
    "COVERAGE:\n"
    "Prefer the 5-10 most consequential clauses over exhaustive listing. Every "
    "high-risk clause must also appear as a red flag with a justification explaining "
    "the concrete consequence. For data_shared, list only data types the document "
    "explicitly names.\n\n"
    "EDGE CASES:\n"
    "If the text is not a ToS/privacy policy or is too fragmentary, return empty "
    "lists, overall_risk 'low', and say so plainly in `summary`."
)


def _strictify(node: object) -> None:
    if isinstance(node, dict):
        if node.get("type") == "object" and "properties" in node:
            node["additionalProperties"] = False
            node["required"] = list(node["properties"].keys())
        for value in node.values():
            _strictify(value)
    elif isinstance(node, list):
        for item in node:
            _strictify(item)


def build_strict_schema(model: type, drop_fields: tuple[str, ...] = ()) -> dict:
    schema = model.model_json_schema()
    for field in drop_fields:
        schema["properties"].pop(field, None)
    _strictify(schema)
    return schema


_SCHEMA = build_strict_schema(ToSRiskReport, drop_fields=("disclaimer",))


def _feedback_for(ungrounded: list[Clause]) -> str:
    quotes = "\n".join(f"- {c.quote!r}" for c in ungrounded)
    return (
        "Your previous response included quotes that do NOT appear verbatim in the "
        "source document:\n" + quotes + "\n\n"
        "Re-extract the report. For EVERY clause, copy the `quote` field "
        "character-for-character from the document. If you cannot find a clause's "
        "text in the source, omit that clause entirely."
    )


def _extract_once(text: str, prior_json: str | None, feedback: str | None) -> tuple[str, ToSRiskReport]:
    messages = [{"role": "user", "content": f"Analyze this document:\n\n{text}"}]
    if prior_json is not None and feedback is not None:
        messages.append({"role": "assistant", "content": prior_json})
        messages.append({"role": "user", "content": feedback})

    response = _client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_config={"format": {"type": "json_schema", "schema": _SCHEMA}},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude refused to analyze this document.")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Output truncated; retry with a higher max_tokens.")

    raw = response.content[0].text
    return raw, ToSRiskReport.model_validate_json(raw)


def analyze_document(text: str, max_retries: int = 2) -> ToSRiskReport:
    """Extract a grounded ToSRiskReport, re-prompting on hallucinated quotes."""
    raw, report = _extract_once(text, prior_json=None, feedback=None)

    for attempt in range(max_retries):
        ungrounded = find_ungrounded(report, text)
        if not ungrounded:
            return report
        logger.warning("attempt %d: %d ungrounded quote(s), re-prompting",
                       attempt + 1, len(ungrounded))
        raw, report = _extract_once(text, prior_json=raw, feedback=_feedback_for(ungrounded))

    # Retries exhausted: never let a hallucination through — drop what's left.
    report, dropped = drop_ungrounded(report, text)
    if dropped:
        logger.warning("dropped %d clause(s) that stayed ungrounded: %s", len(dropped), dropped)
    return report