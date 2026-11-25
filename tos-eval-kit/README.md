# ToS Analyzer — Evaluation Kit

`gold_labels.json` is the **hand-labeled gold dataset** (human ground truth,
n = 3 documents). `score.py` compares YOUR model's output to it and prints
metrics. No API calls — it only reads files you already have.

## Files
- `gold_labels.json` — the dataset: 3 documents, 25 labeled clauses
  (type, risk, section, verbatim quote), plus an `absent` list per doc for the
  over-flag check. **This is the data — verify it with your team.**
- `score.py` — the scorer (reads the gold + your files).
- `model.template.json` — the shape a `<doc>.model.json` should have.

## Steps
1. Save the ToS text you fed the model as `perplexity.txt`, `instagram.txt`,
   `anthropic.txt` (gold quotes are verbatim from these).
2. Run your app on each doc; save its JSON as `perplexity.model.json`,
   `instagram.model.json`, `anthropic.model.json`.
3. `python score.py`  →  prints metrics + writes `results.md`.

## Metrics (per doc + averaged)
- **Grounding rate** — % of the model's quotes that appear in the source.
- **Recall on gold types** — of the clauses a human marked, how many the model found.
- **Risk-level agreement** — on clauses both found, did low/med/high match?
- **Overall risk** — gold vs model.
- **Missed by model** / **Model-only** — the disagreement in both directions.
- **False positive** — a `Model-only` type that gold marked `absent`
  (for Anthropic: arbitration or class_action_waiver = a real over-flag).

## Honest notes
- n = 3. Report the number with every metric; treat as indicative.
- The gold is the human ground truth — have Supreeth and Iffath verify it.
- The finding is the *disagreement*, not a perfect match.
- If a gold quote shows ungrounded, your saved source differs slightly — fix that
  one quote's text in `gold_labels.json`.
