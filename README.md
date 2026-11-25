# ToS Risk Analyzer

Turns the text of a Terms-of-Service or privacy policy into a **validated, structured
risk report** — and refuses to report any clause it can't point to in the source.

> ⚠️ **Not legal advice.** This tool summarizes and flags potential risks in plain
> English. It is not a substitute for review by a qualified lawyer, and it can miss
> things. The disclaimer is baked into the response schema so it travels with every
> report rather than living only in this README.

---

## The problem this solves

Getting JSON out of an LLM is easy. Getting JSON you can **trust** is not.

Constrained decoding guarantees the *shape* of a response — the right fields, the
right types, valid enums. It guarantees nothing about whether the content is **true
to the source document**. A model can return a clause that is perfectly schema-valid
and completely fabricated, and both the API's grammar and Pydantic will wave it
through.

For a tool that tells people what legal rights they're giving up, that failure mode
is unacceptable. So this project treats **shape** and **truth** as two independent
gates.

## How it works

```
document text
     │
     ▼
┌─────────────────────────────────────────────┐
│ 1. EXTRACT   Claude structured outputs      │
│              JSON Schema derived from the   │  shape GUARANTEED
│              Pydantic model, compiled to a  │  (constrained decoding)
│              grammar server-side            │
└─────────────────────────────────────────────┘
     │ guaranteed-shaped JSON
     ▼
┌─────────────────────────────────────────────┐
│ 2. VALIDATE  ToSRiskReport.model_validate   │  semantic rules the
│              e.g. high-severity red flags   │  grammar cannot express
│              require a real justification   │
└─────────────────────────────────────────────┘
     │ shape-valid report
     ▼
┌─────────────────────────────────────────────┐
│ 3. GROUND    every clause.quote must appear │  ← the point of the project
│              verbatim in the source text    │
└─────────────────────────────────────────────┘
     │
     ├── all grounded ──────────────────► return report
     │
     └── hallucinated quote found
              │
              ▼
     ┌──────────────────────────┐
     │ 4. RETRY  re-prompt with │
     │    the offending quotes  │──► back to step 1 (max 2x)
     └──────────────────────────┘
              │ still ungrounded after retries
              ▼
     ┌──────────────────────────┐
     │ 5. DROP  final safety net│──► return report without them
     └──────────────────────────┘
```

The retry **fixes** hallucinations; the drop **guarantees** they never escape.

## Quick start

```bash
git clone <your-repo-url> && cd ToS-Risk-Analyzer
python -m venv .venv && .venv\Scripts\Activate.ps1   # Windows
pip install -e . && pip install -r requirements.txt
cp .env.example .env                                  # add your ANTHROPIC_API_KEY
```

```bash
python -m tos_analyzer.cli tests/fixtures/sample_tos.txt   # CLI
uvicorn tos_analyzer.api:app --reload                      # API → /docs
pytest                                                     # 10 offline tests, no key
pytest -m live                                             # 3 tests that call the API
```

## Design decisions & tradeoffs

**Native structured outputs over forced tool use.** `contrast.py` implements the same
extraction three ways — native structured outputs, forced tool use, and prompt-and-pray
JSON mode — so the difference is observable rather than theoretical. Native constrained
decoding makes invalid output *unsamplable*; tool use makes it merely unlikely; JSON
mode makes it a request. I'd still reach for tool use inside an agent loop where the
model needs real tools. The prompt-and-pray version has already broken once in
development, when the assistant-prefill hack it depended on stopped being supported —
a good illustration of why leaning on tricks ages badly.

**Grounding is normalized exact-substring matching, not fuzzy matching.**
`_normalize()` folds case, collapses whitespace, and unifies curly quotes and dashes —
the cosmetic drift models introduce without changing meaning. It deliberately does
**not** strip punctuation, digits, or negations, because "30 days" vs "60 days" and
"may" vs "may not" are exactly the differences that matter in legal text. A fuzzy
match would tolerate more paraphrase, but every point of tolerance is a point where a
hallucination can pass. Two tests pin this line from both sides:
`test_tolerates_cosmetic_differences` fails if it gets too strict,
`test_rejects_paraphrase` fails if it gets too loose.

**Semantic validation is a crude proxy.** The "high-severity red flags need a real
justification" rule is a 15-character length check. A model could write 15 characters
of nonsense and pass. A real semantic check (does the justification actually reference
the clause?) would likely need a second model call — I chose the cheap proxy knowingly
rather than accidentally.

**The schema is derived, never hand-written.** `build_strict_schema()` transforms
`model_json_schema()` output to meet strict-mode rules (every property required,
`additionalProperties: false`) and drops fields we inject ourselves, like the constant
disclaimer. Change the Pydantic model and the API contract follows automatically.

**Error codes assign blame honestly.** A model refusal is a 422 (their document is the
problem); an output truncation is a 500 (my `max_tokens` is the problem). Both surface
as `RuntimeError` internally. Distinguishing them by string-matching the message is a
known weakness — custom exception classes are the right fix and are not yet done.

## Known limitations

- **Long documents** can exceed `max_tokens` and fail with a 500. Chunk-and-merge is
  the fix; the current ceiling is a real constraint, not an oversight.
- **Grounding verifies quotes, not summaries.** A `plain_english_summary` can still
  mischaracterize a clause whose quote is genuine.
- **Live tests are non-deterministic** by nature. They assert properties
  ("not high risk") rather than exact values, because flaky tests get ignored.
- `contrast.py` imports private names from `extract.py` — acceptable for a teaching
  module, not for production.

## Tech

Python 3.11+ · Pydantic v2 · Claude structured outputs (`output_config.format`) ·
FastAPI · pytest · Docker