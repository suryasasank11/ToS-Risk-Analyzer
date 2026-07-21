"""Phase 5 — the SAME extraction, three ways. A teaching module, not production code.

Run:  PYTHONPATH=src python -m tos_analyzer.contrast tests/fixtures/messy.txt

Method A: native structured outputs  -> shape GUARANTEED by constrained decoding
Method B: forced tool use            -> shape strongly steered, not guaranteed
Method C: prompt-and-pray JSON mode  -> shape merely requested; you clean up the mess
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pydantic import ValidationError

from .extract import MODEL, SYSTEM_PROMPT, _SCHEMA, _client
from .models import ToSRiskReport

USER = "Analyze this document:\n\n{text}"


# --- A: native structured outputs -------------------------------------------
def method_a_structured(text: str) -> ToSRiskReport:
    """The grammar makes schema-invalid tokens unsamplable. Nothing to clean up."""
    r = _client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": USER.format(text=text)}],
        output_config={"format": {"type": "json_schema", "schema": _SCHEMA}},
    )
    return ToSRiskReport.model_validate_json(r.content[0].text)


# --- B: forced tool use ------------------------------------------------------
def method_b_tool_use(text: str) -> ToSRiskReport:
    """The old trick: your schema masquerades as a tool's input_schema.

    tool_choice forces the call, so the model must emit args matching the schema.
    You dig the JSON out of a tool_use block instead of reading .text.
    """
    r = _client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": USER.format(text=text)}],
        tools=[{
            "name": "record_risk_report",
            "description": "Record the structured ToS risk report.",
            "input_schema": _SCHEMA,
        }],
        tool_choice={"type": "tool", "name": "record_risk_report"},
    )
    block = next(b for b in r.content if b.type == "tool_use")
    return ToSRiskReport.model_validate(block.input)


# --- C: prompt-and-pray ------------------------------------------------------
def method_c_json_mode(text: str) -> ToSRiskReport:
    """No schema enforcement at all. Note everything we must do defensively."""
    r = _client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT + (
            "\n\nRespond with ONLY a JSON object matching this schema. No prose, "
            "no markdown fences, no explanation before or after:\n" + json.dumps(_SCHEMA)
        ),
        messages=[{"role": "user", "content": USER.format(text=text)}],
    )
    raw = r.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()   # strip fences
    if (start := raw.find("{")) > 0:                                   # strip preamble
        raw = raw[start:]
    if (end := raw.rfind("}")) != -1:                                  # strip postamble
        raw = raw[: end + 1]
    return ToSRiskReport.model_validate_json(raw)

METHODS = {
    "A native structured outputs": method_a_structured,
    "B forced tool use          ": method_b_tool_use,
    "C prompt-and-pray JSON     ": method_c_json_mode,
}


def main() -> None:
    text = Path(sys.argv[1]).read_text(encoding="utf-8")
    for name, fn in METHODS.items():
        try:
            report = fn(text)
            print(f"{name} -> OK   clauses={len(report.clauses)} risk={report.overall_risk}")
        except ValidationError as e:
            print(f"{name} -> PYDANTIC FAIL: {e.error_count()} error(s)")
        except (json.JSONDecodeError, ValueError) as e:
            print(f"{name} -> PARSE FAIL: {type(e).__name__}: {e}")
        except Exception as e:
            print(f"{name} -> ERROR: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()