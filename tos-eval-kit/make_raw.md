# How to produce the grounding-ablation files (`<doc>.raw.json`)

The ablation needs the model's output **with grounding turned OFF** — i.e. every
clause the model emitted, with no retry and no drop. Your normal `.model.json`
is post-gate (already 100% grounded), so it can't show what grounding caught.

## Option A — add a flag to the CLI (cleanest, ~6 lines)

In `extract.py`, your `analyze_document(text)` runs the retry/drop loop. Add a
parameter that skips it:

```python
def analyze_document(text, max_retries=1, drop_ungrounded=True):
    ...
    # after the first model call, before the retry/drop logic:
    if not drop_ungrounded:
        return report            # raw, pre-grounding output
    ...                          # existing retry + drop code unchanged
```

In `cli.py`, add a `--no-grounding` flag:

```python
no_ground = "--no-grounding" in args
if no_ground:
    args.remove("--no-grounding")
...
report = analyze_document(text, drop_ungrounded=not no_ground)
```

Then generate the raw files:

```powershell
cd C:\Users\koush\Documents\ToS-Risk-Analyzer
$env:PYTHONPATH = "src"
python -m tos_analyzer.cli tos-eval-kit\tiktok.txt     --no-grounding --out tos-eval-kit\tiktok.raw.json
python -m tos_analyzer.cli tos-eval-kit\roblox.txt     --no-grounding --out tos-eval-kit\roblox.raw.json
python -m tos_analyzer.cli tos-eval-kit\rockstar.txt   --no-grounding --out tos-eval-kit\rockstar.raw.json
python -m tos_analyzer.cli tos-eval-kit\linkedin.txt   --no-grounding --out tos-eval-kit\linkedin.raw.json
python -m tos_analyzer.cli tos-eval-kit\paypal.txt     --no-grounding --out tos-eval-kit\paypal.raw.json
python -m tos_analyzer.cli tos-eval-kit\duckduckgo.txt --no-grounding --out tos-eval-kit\duckduckgo.raw.json
```

`eval_full.py` auto-detects any `<doc>.raw.json` and prints the ablation line:
"X% of clauses carried an ungrounded quote that the gate removed."

## Option B — if you don't want to touch extract.py

Your CLI already prints `attempt 1: N ungrounded quote(s), re-prompting` to the
console. That **N is the pre-grounding hallucination count** for that doc. Run
each doc once, record the N it prints, and sum them — that's your ablation number
by hand. Less clean, but no code change.

## What to report

"Across the 9 documents, without the grounding gate K of M emitted clauses (≈P%)
contained a quote not present in the source. The gate removed all of them, so the
delivered reports contained zero fabricated quotes." That sentence is your thesis,
proven with a number.
