# Trust, but Verify — Grounded, Human-Auditable ToS Risk Analyzer

CMSC 691 (Human–AI Interaction) course project.

A tool that reads a **Terms-of-Service** agreement and returns a **structured, source-checked
risk report**. Every clause it reports carries a quote copied from the document, and a
deterministic **grounding** step verifies that quote appears **verbatim** in the source and
drops any clause that fails. Constrained decoding guarantees the output *shape*; grounding
guarantees *faithfulness* to the source.

The system ships as three surfaces over one pipeline: a **web app**, a **REST API**, and a
**command-line tool**.

> **Not legal advice.** The tool surfaces and rates clauses to help a reader go faster; the
> risk ratings are a model judgment, not a legal determination.

---

## ⚡ Fastest look — no install, no API key (30 seconds)

To just *see* what the tool produces, with nothing to set up, open the web app and click
**load sample → Analyze document**.

**Windows (PowerShell)**
```powershell
start frontend\index.html
```

**macOS**
```bash
open frontend/index.html
```

**Linux**
```bash
xdg-open frontend/index.html
```

Then in the page: click **load sample**, then **Analyze document**. Click any highlighted clause
to jump to its exact quote. This uses a built-in saved analysis, so it needs **no server and no
API key**. To analyze your *own* documents live, do the full setup below.

---

## Requirements

- **Python 3.10 or newer** — check with:
  ```powershell
  python --version
  ```
- An **Anthropic API key** — needed only for the live pipeline (API, CLI, evaluation). The web-app
  demo above needs no key.

---

## Setup (one time)

Run these from the repository root (the folder containing `pyproject.toml`).

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
notepad .env
```

**macOS / Linux**
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
nano .env
```

In the `.env` file that opens, set your key and save:
```
ANTHROPIC_API_KEY=sk-ant-...your real key...
```

> `pip install -e .` installs the `tos_analyzer` package and all dependencies from
> `pyproject.toml`. Do **not** use `pip install -r requirements.txt` and do **not** set
> `PYTHONPATH` — the editable install handles both.

---

## Run it

Every command below assumes the virtual environment is **activated** (you ran the activate line
from Setup). If you open a new terminal, activate it again first:

**Windows (PowerShell)**
```powershell
.venv\Scripts\Activate.ps1
```
**macOS / Linux**
```bash
source .venv/bin/activate
```

### 1. REST API
```powershell
uvicorn tos_analyzer.api:app --reload
```
- Service: <http://127.0.0.1:8000>
- Interactive docs (click "Try it out"): <http://127.0.0.1:8000/docs>
- Endpoint: `POST /analyze` with body `{"text": "...", "max_retries": 1}`

Leave this running in its own terminal.

### 2. Web app (live)
With the API running, open the page in a **second** terminal:

**Windows (PowerShell)**
```powershell
start frontend\index.html
```
**macOS**
```bash
open frontend/index.html
```
The endpoint field at the top right is already set to `http://127.0.0.1:8000`. Paste any
agreement and click **Analyze document**.

### 3. Command line
Prints the JSON report to the screen:
```powershell
python -m tos_analyzer.cli tos-eval-kit\corpus\tiktok.txt
```
Save it to a file instead:
```powershell
python -m tos_analyzer.cli tos-eval-kit\corpus\tiktok.txt > report.json
```
(macOS / Linux: use forward slashes, e.g. `tos-eval-kit/corpus/tiktok.txt`.)

### 4. Docker (optional — runs the API in a container)
```powershell
docker compose up --build
```
Serves the API on <http://127.0.0.1:8000>, reading your key from `.env`.

---

## Tests (offline — no API key needed)
```powershell
pip install -e ".[test]"
pytest
```

---

## Reproduce the paper's results

All numbers and figures come from `tos-eval-kit/`. The corpus (9 real agreements) and the
hand-labeled gold set (65 clauses) are included.

```powershell
# 1. generate model output for every corpus document  (needs the API key)
python gen_all.py

# 2. score against the gold set  ->  tos-eval-kit\results\results_full.md
cd tos-eval-kit
python -I eval_full.py

# 3. regenerate the report figures  ->  tos-eval-kit\results\*.png
pip install matplotlib numpy
python make_figs.py
```

`results_full.md` holds the per-document precision/recall/F1/grounding table, the per-domain and
per-clause breakdowns, the risk confusion matrix, and the advanced risk metrics (quadratic
weighted kappa, mean signed error). Step 1 calls the model; steps 2–3 are offline.

---

## Repository layout
```
src/tos_analyzer/      the pipeline
  models.py            Pydantic v2 schema (report, clause, red flag) + validators
  extract.py           Claude structured-output call + grounding retry/drop loop
  grounding.py         deterministic verbatim-quote check (pure function, no network)
  api.py               FastAPI service (/health, /analyze)
  cli.py               command-line entry point
frontend/index.html    the auditable web UI (two-pane, click-to-verify; offline demo built in)
tests/                 pytest unit tests (offline)
gen_all.py             generate a .model.json for every corpus document
tos-eval-kit/          the evaluation that produces the report's numbers
```

---

## Troubleshooting

- **Web app says "Could not reach the API"** — the API isn't running. Either start it
  (`uvicorn tos_analyzer.api:app --reload`) or just use **load sample**, which works offline.
- **API returns `502 — Upstream model provider returned an error`** — the Anthropic call failed.
  Look at the uvicorn terminal for the `upstream API error:` line. Usual causes:
  - `authentication_error` → the key in `.env` is missing, wrong, or still the placeholder.
  - `credit balance is too low` → add credits at console.anthropic.com.
  - `not_found_error` → the model id in `src/tos_analyzer/extract.py` (`MODEL = ...`) was retired;
    set it to a current model such as `claude-sonnet-5`.
- **`pip` can't find the package / `ModuleNotFoundError: tos_analyzer`** — make sure the virtual
  environment is activated and you ran `pip install -e .` from the repo root.