"""
eval_full.py  —  extended evaluation for the ToS Risk Analyzer.

Produces, for the final report:
  1. Grounding + grounding ABLATION (with vs without the grounding gate)
  2. Per-subgroup breakdowns: by risk level, by clause type, by document category
  3. Over-flagging on "absent" clause types (false-positive test)
  4. Risk confusion matrix (model vs gold on matched clauses)
  5. CSV exports of over-flagged and missed clauses for manual error analysis

Run from inside tos-eval-kit/ :
    python -I eval_full.py

Expects, in the same folder:
    gold_labels.json
    <doc>.txt            (source text, per doc)
    <doc>.model.json     (model output from the CLI, post-grounding)
    <doc>.raw.json       (OPTIONAL: model output with grounding OFF — see make_raw.md)

Writes: results_full.md, risk_confusion.png (if matplotlib), overflags_review.csv, misses_review.csv
"""
from __future__ import annotations
import json, re, csv, sys, unicodedata, pathlib
from collections import defaultdict, Counter

BASE = pathlib.Path(__file__).resolve().parent
# Auto-detect layout: use corpus/ and model_out/ if they exist, else read flat.
CORPUS  = (BASE / "corpus")    if (BASE / "corpus").exists()    else BASE
MODELS  = (BASE / "model_out") if (BASE / "model_out").exists() else BASE
RESULTS = (BASE / "results")   if (BASE / "results").exists()   else BASE
RESULTS.mkdir(exist_ok=True)
SPAN_THRESHOLD = 0.5            # token-overlap threshold for a span match
RISK_ORDER = ["low", "medium", "high"]

# Map each doc_id to a coarse category for the per-category breakdown.
# Edit this if you add docs.
DOC_CATEGORY = {
    "perplexity": "ai_search", "anthropic": "ai_search",
    "instagram": "social", "tiktok": "social",
    "roblox": "gaming", "rockstar": "gaming",
    "paypal": "fintech",
    "linkedin": "professional",
    "duckduckgo": "privacy",
}

# ---------- helpers ----------
def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s.casefold()).strip()

def tokens(s: str) -> set:
    return set(re.findall(r"[a-z0-9$]+", normalize(s)))

def span_overlap(a: str, b: str) -> float:
    """Token overlap coefficient: |A∩B| / min(|A|,|B|)."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))

def clause_risk(c: dict) -> str:
    return c.get("risk") or c.get("risk_level") or ""

def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))

# ---------- matching ----------
def match(gold_clauses, model_clauses):
    """Greedy best-overlap match: same type AND overlap>=threshold. Each gold used once."""
    matched = []          # (gold, model, overlap)
    used_gold = set()
    extras = []           # model clauses with no gold match (over-flags)
    for mc in model_clauses:
        best, best_ov = None, 0.0
        for gi, gc in enumerate(gold_clauses):
            if gi in used_gold or gc["type"] != mc["type"]:
                continue
            ov = span_overlap(gc["quote"], mc["quote"])
            if ov >= SPAN_THRESHOLD and ov > best_ov:
                best, best_ov = gi, ov
        if best is not None:
            used_gold.add(best)
            matched.append((gold_clauses[best], mc, best_ov))
        else:
            extras.append(mc)
    misses = [gc for gi, gc in enumerate(gold_clauses) if gi not in used_gold]
    return matched, extras, misses

def prf(n_match, n_model, n_gold):
    p = n_match / n_model if n_model else 0.0
    r = n_match / n_gold if n_gold else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return p, r, f

# ---------- main ----------
def main():
    gold_data = load_json(BASE / "gold_labels.json")
    docs = gold_data["documents"] if isinstance(gold_data, dict) else gold_data

    per_doc = []
    all_matched, all_extras, all_misses = [], [], []
    ground_total = ground_ok = 0
    raw_total = raw_ok = 0
    have_raw = False
    confusion = defaultdict(int)          # (gold_risk, model_risk) -> count
    overflag_rows, miss_rows = [], []
    absent_hits = []                      # (doc, type) model flagged a type gold says is absent

    for d in docs:
        doc = d["doc_id"]
        src = CORPUS / (d.get("source_file") or f"{doc}.txt")
        mpath = MODELS / f"{doc}.model.json"
        if not src.exists() or not mpath.exists():
            print(f"  [skip] {doc}: missing {'txt' if not src.exists() else 'model.json'}")
            continue
        nsrc = normalize(src.read_text(encoding="utf-8"))
        gold = d["clauses"]
        model = load_json(mpath).get("clauses", [])

        # grounding on model output (post-gate)
        for mc in model:
            ground_total += 1
            if normalize(mc["quote"]) in nsrc:
                ground_ok += 1

        # grounding ABLATION on raw output if present
        rpath = MODELS / f"{doc}.raw.json"
        if rpath.exists():
            have_raw = True
            for rc in load_json(rpath).get("clauses", []):
                raw_total += 1
                if normalize(rc["quote"]) in nsrc:
                    raw_ok += 1

        matched, extras, misses = match(gold, model)
        p, r, f = prf(len(matched), len(model), len(gold))
        risk_ok = sum(1 for g, m, _ in matched if clause_risk(g) == clause_risk(m))
        risk_rate = risk_ok / len(matched) if matched else 0.0
        per_doc.append((doc, len(model), len(gold), len(matched), p, r, f, risk_rate))

        for g, m, _ in matched:
            confusion[(clause_risk(g), clause_risk(m))] += 1
        for mc in extras:
            overflag_rows.append([doc, mc["type"], clause_risk(mc), mc["quote"][:160]])
        for gc in misses:
            miss_rows.append([doc, gc["type"], clause_risk(gc), gc["quote"][:160]])

        # absent / false-positive test
        for t in d.get("absent", []):
            if any(mc["type"] == t for mc in model):
                absent_hits.append((doc, t))

        all_matched += [(doc, g, m) for g, m, _ in matched]
        all_extras += [(doc, m) for m in extras]
        all_misses += [(doc, g) for g in misses]

    # ---------- aggregate ----------
    tot_model = sum(x[1] for x in per_doc)
    tot_gold = sum(x[2] for x in per_doc)
    tot_match = sum(x[3] for x in per_doc)
    P, R, F = prf(tot_match, tot_model, tot_gold)
    risk_match = sum(1 for _, g, m in all_matched if clause_risk(g) == clause_risk(m))
    RISK = risk_match / len(all_matched) if all_matched else 0.0
    GROUND = ground_ok / ground_total if ground_total else 0.0

    # by risk level (recall per gold risk; precision per predicted risk)
    gold_by_risk = Counter(clause_risk(g) for _, g in [(d, g) for d in docs for g in d["clauses"]])
    match_by_gold_risk = Counter(clause_risk(g) for _, g, _ in all_matched)
    model_by_pred_risk = Counter()
    match_by_pred_risk = Counter()
    for doc, g, m in all_matched:
        match_by_pred_risk[clause_risk(m)] += 1
    for doc, m in all_extras:
        model_by_pred_risk[clause_risk(m)] += 1
    for doc, g, m in all_matched:
        model_by_pred_risk[clause_risk(m)] += 1

    # by clause type
    type_gold = Counter(g["type"] for _, g in [(d, g) for d in docs for g in d["clauses"]])
    type_match = Counter(g["type"] for _, g, _ in all_matched)
    type_model = Counter()
    for _, g, m in all_matched:
        type_model[m["type"]] += 1
    for _, m in all_extras:
        type_model[m["type"]] += 1

    # by document category
    cat = defaultdict(lambda: [0, 0, 0])   # cat -> [model, gold, match]
    for doc, nm, ng, nmatch, *_ in per_doc:
        c = DOC_CATEGORY.get(doc, "other")
        cat[c][0] += nm; cat[c][1] += ng; cat[c][2] += nmatch

    # ---------- write markdown ----------
    out = []
    out.append("# ToS Analyzer — extended evaluation\n")
    out.append(f"n = {len(per_doc)} documents, {tot_gold} gold clauses.\n")

    out.append("## 1. Grounding and ablation\n")
    out.append(f"- With grounding gate (model output): **{ground_ok}/{ground_total} = {GROUND:.0%}** quotes verbatim.\n")
    if have_raw:
        raw_rate = raw_ok / raw_total if raw_total else 0.0
        out.append(f"- WITHOUT grounding gate (raw output): {raw_ok}/{raw_total} = {raw_rate:.0%} verbatim "
                   f"→ **{(1-raw_rate):.0%} of clauses carried an ungrounded quote that the gate removed.**\n")
    else:
        out.append("- (No `<doc>.raw.json` found — see make_raw.md to produce the ablation number.)\n")

    out.append("\n## 2. Per-document (strict span match)\n")
    out.append("| doc | model | gold | matched | precision | recall | F1 | risk agree |\n|---|---|---|---|---|---|---|---|\n")
    for doc, nm, ng, nmatch, p, r, f, rr in per_doc:
        out.append(f"| {doc} | {nm} | {ng} | {nmatch} | {p:.0%} | {r:.0%} | {f:.0%} | {rr:.0%} |\n")
    out.append(f"| **avg/total** | {tot_model} | {tot_gold} | {tot_match} | **{P:.0%}** | **{R:.0%}** | **{F:.0%}** | **{RISK:.0%}** |\n")

    out.append("\n## 3a. By risk level\n")
    out.append("| gold risk | gold clauses | found (recall) |\n|---|---|---|\n")
    for rk in RISK_ORDER:
        g = gold_by_risk.get(rk, 0); mch = match_by_gold_risk.get(rk, 0)
        out.append(f"| {rk} | {g} | {mch}/{g} = {(mch/g if g else 0):.0%} |\n")

    out.append("\n## 3b. By clause type\n")
    out.append("| type | gold | matched | model emitted | recall | precision |\n|---|---|---|---|---|---|\n")
    for t in sorted(type_gold, key=lambda x: -type_gold[x]):
        g = type_gold[t]; mch = type_match.get(t, 0); mo = type_model.get(t, 0)
        rec = mch / g if g else 0; pre = mch / mo if mo else 0
        out.append(f"| {t} | {g} | {mch} | {mo} | {rec:.0%} | {pre:.0%} |\n")

    out.append("\n## 3c. By document category\n")
    out.append("| category | model | gold | matched | precision | recall | F1 |\n|---|---|---|---|---|---|---|\n")
    for c, (nm, ng, nmatch) in sorted(cat.items()):
        p, r, f = prf(nmatch, nm, ng)
        out.append(f"| {c} | {nm} | {ng} | {nmatch} | {p:.0%} | {r:.0%} | {f:.0%} |\n")

    out.append("\n## 4. Over-flagging on ABSENT clause types (false-positive test)\n")
    if absent_hits:
        for doc, t in absent_hits:
            out.append(f"- **{doc}**: model flagged `{t}`, which the gold marks as absent — over-flag.\n")
    else:
        out.append("- None. The model did not flag any clause type the gold marks absent. (Good.)\n")

    out.append("\n## 5. Risk confusion matrix (matched clauses: gold rows, model cols)\n")
    out.append("| gold \\\\ model | low | medium | high |\n|---|---|---|---|\n")
    for gr in RISK_ORDER:
        row = " | ".join(str(confusion.get((gr, mr), 0)) for mr in RISK_ORDER)
        out.append(f"| {gr} | {row} |\n")
    out.append(f"\nExact risk agreement over matched clauses: **{RISK:.0%}**.\n")

    # ---------- 6. advanced risk metrics (weighted kappa, ordinal error) ----------
    idx = {r: i for i, r in enumerate(RISK_ORDER)}
    Mx = [[confusion.get((gr, mr), 0) for mr in RISK_ORDER] for gr in RISK_ORDER]
    Ntot = sum(sum(r) for r in Mx)
    out.append("\n## 6. Advanced risk metrics (chance-corrected, ordinal)\n")
    if Ntot:
        rows_t = [sum(Mx[i]) for i in range(3)]
        cols_t = [sum(Mx[i][j] for i in range(3)) for j in range(3)]
        po = sum(Mx[i][i] for i in range(3)) / Ntot
        pe = sum(rows_t[i] * cols_t[i] for i in range(3)) / (Ntot ** 2)
        kappa = (po - pe) / (1 - pe) if pe != 1 else 1.0
        def wkappa(power):
            num = sum((abs(i - j) ** power) * Mx[i][j] for i in range(3) for j in range(3))
            den = sum((abs(i - j) ** power) * (rows_t[i] * cols_t[j] / Ntot)
                      for i in range(3) for j in range(3))
            return 1 - num / den if den else 1.0
        lwk, qwk = wkappa(1), wkappa(2)
        signed = sum((j - i) * Mx[i][j] for i in range(3) for j in range(3)) / Ntot
        mae = sum(abs(j - i) * Mx[i][j] for i in range(3) for j in range(3)) / Ntot
        off1 = sum(Mx[i][j] for i in range(3) for j in range(3) if abs(i - j) == 1)
        off2 = sum(Mx[i][j] for i in range(3) for j in range(3) if abs(i - j) == 2)

        def band(k):
            return ("poor" if k < 0 else "slight" if k < .2 else "fair" if k < .4
                    else "moderate" if k < .6 else "substantial" if k < .8 else "almost perfect")
        out.append(f"- Raw agreement: {po:.0%} (chance-inflated; shown for reference only)\n")
        out.append(f"- Cohen's kappa (unweighted): **{kappa:.2f}** ({band(kappa)})\n")
        out.append(f"- Linear weighted kappa: **{lwk:.2f}** ({band(lwk)})\n")
        out.append(f"- **Quadratic weighted kappa: {qwk:.2f}** ({band(qwk)}) "
                   f"— headline ordinal agreement metric\n")
        out.append(f"- Mean signed error (model - human): **{signed:+.2f}** severity levels "
                   f"({'over' if signed > 0 else 'under'}-rates on average)\n")
        out.append(f"- Mean absolute error: **{mae:.2f}** severity levels\n")
        out.append(f"- Disagreements: {off1} adjacent (off-by-one), {off2} extreme "
                   f"(low<->high). "
                   f"{'No extreme errors — the model is never catastrophically wrong on severity.' if off2 == 0 else ''}\n")
    else:
        out.append("- (no matched clauses)\n")

    (RESULTS / "results_full.md").write_text("".join(out), encoding="utf-8")

    # CSVs for manual error analysis
    with open(RESULTS / "overflags_review.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["doc", "type", "model_risk", "quote",
            "bucket (fill: real_error / span_artifact / gold_missed)"])
        for row in overflag_rows: w.writerow(row + [""])
    with open(RESULTS / "misses_review.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["doc", "type", "gold_risk", "quote", "note"])
        for row in miss_rows: w.writerow(row + [""])

    # confusion figure (optional)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        M = np.array([[confusion.get((gr, mr), 0) for mr in RISK_ORDER] for gr in RISK_ORDER])
        fig, ax = plt.subplots(figsize=(4, 3.4))
        ax.imshow(M, cmap="Reds")
        ax.set_xticks(range(3)); ax.set_xticklabels(RISK_ORDER)
        ax.set_yticks(range(3)); ax.set_yticklabels(RISK_ORDER)
        ax.set_xlabel("model"); ax.set_ylabel("gold")
        for i in range(3):
            for j in range(3):
                ax.text(j, i, M[i, j], ha="center", va="center",
                        color="white" if M[i, j] > M.max()/2 else "black")
        ax.set_title("Risk rating: gold vs model")
        fig.tight_layout(); fig.savefig(RESULTS / "risk_confusion.png", dpi=150)
        fig_note = "risk_confusion.png written."
    except Exception as e:
        fig_note = f"(matplotlib not available: {e}; skipped figure)"

    # console summary
    print("".join(out))
    print(f"\nFiles written: results_full.md, overflags_review.csv, misses_review.csv")
    print(fig_note)

if __name__ == "__main__":
    main()