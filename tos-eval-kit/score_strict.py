"""score_strict.py — a stricter, more honest evaluation of your model vs. gold.

Same real inputs as score.py:
  gold_labels.json + <doc>.txt + <doc>.model.json   (any text encoding)

Stricter than score.py in three ways:
  1. SPAN-LEVEL matching: a gold clause counts as "found" only if a model clause
     of the SAME type also QUOTES THE SAME PASSAGE (token-overlap >= THRESHOLD
     against the gold quote). Same category from the wrong sentence does NOT count.
  2. PRECISION + F1, not just recall: over-flagging now costs you.
  3. EXACT risk match, scored only over span-matched clauses.

Grounding is unchanged (quote really in the source) — that part is objective.

Run from inside the folder:  python score_strict.py
"""
from __future__ import annotations
import json, re, unicodedata
from pathlib import Path

HERE = Path(__file__).parent
CORPUS = (HERE/"corpus") if (HERE/"corpus").exists() else HERE
MODELS = (HERE/"model_out") if (HERE/"model_out").exists() else HERE
RESULTS = (HERE/"results") if (HERE/"results").exists() else HERE
THRESHOLD = 0.5          # token-overlap needed to call two quotes the "same span"
RISK = {"low": 0, "medium": 1, "high": 2}
_TIDY = str.maketrans({"\u2018":"'","\u2019":"'","\u201c":'"',"\u201d":'"',"\u2013":"-","\u2014":"-"})

def norm(t):
    t = unicodedata.normalize("NFKC", t or "").translate(_TIDY).casefold()
    return re.sub(r"\s+", " ", t).strip()
def toks(t): return set(re.findall(r"[a-z0-9]+", norm(t)))
def overlap(a, b):
    A, B = toks(a), toks(b)
    if not A or not B: return 0.0
    return len(A & B) / min(len(A), len(B))     # asymmetric: model span may be shorter
def grounded(q, s): return bool(q) and norm(q) in s
def ntype(t): return re.sub(r"[\s-]+", "_", (t or "").strip().casefold())

def read_json(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig","utf-16","utf-8","latin-1"):
        try: return json.loads(raw.decode(enc))
        except Exception: continue
    raise ValueError("could not parse JSON")
def read_text(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig","utf-16","utf-8","latin-1"):
        try: return raw.decode(enc)
        except Exception: continue
    return raw.decode("utf-8", errors="ignore")

def load_model(path):
    data = read_json(path)
    cl = data["clauses"] if isinstance(data, dict) else data
    rows = [{"type": ntype(c.get("type","")),
             "risk": (c.get("risk_level") or c.get("risk") or "").casefold(),
             "quote": c.get("quote","")} for c in cl]
    return rows, (data.get("overall_risk") if isinstance(data, dict) else None)

def score_doc(entry, lines):
    doc = entry["doc_id"]
    src_p, mdl_p = CORPUS/f"{doc}.txt", MODELS/f"{doc}.model.json"
    if not src_p.exists() or not mdl_p.exists():
        lines.append(f"## {doc}: SKIPPED (need {src_p.name}+{mdl_p.name})\n"); return None
    if mdl_p.stat().st_size == 0:
        lines.append(f"## {doc}: SKIPPED ({mdl_p.name} empty)\n"); return None
    src = norm(read_text(src_p))
    try: model, m_overall = load_model(mdl_p)
    except Exception as e:
        lines.append(f"## {doc}: SKIPPED ({mdl_p.name}: {e})\n"); return None

    gold = [{"type": ntype(c["type"]), "risk": c["risk"], "quote": c["quote"]} for c in entry["clauses"]]

    # --- span-level matching: greedy, one model clause per gold clause ---
    used = set()
    matches = []           # (gold, model) pairs matched at span level
    for g in gold:
        best, best_ov = None, 0.0
        for i, m in enumerate(model):
            if i in used or m["type"] != g["type"]:
                continue
            ov = overlap(m["quote"], g["quote"])
            if ov > best_ov:
                best, best_ov, best_i = m, ov, i
        if best and best_ov >= THRESHOLD:
            used.add(best_i); matches.append((g, best))

    tp = len(matches)
    n_gold = len(gold)
    n_model = len(model)
    recall = tp / n_gold if n_gold else 0.0
    precision = tp / n_model if n_model else 0.0
    f1 = (2*precision*recall/(precision+recall)) if (precision+recall) else 0.0

    # strict risk agreement over span-matched pairs (exact)
    risk_ok = sum(1 for g, m in matches if m["risk"] == g["risk"])
    ragree = risk_ok / tp if tp else 0.0

    # grounding (unchanged, objective)
    gnd = sum(1 for m in model if grounded(m["quote"], src))
    grate = gnd / n_model if n_model else 0.0

    # over-flag: model clauses that matched no gold span
    matched_model = {id(m) for _, m in matches}
    overflag = [m["type"] for m in model if id(m) not in matched_model]
    missed = [g["type"] for g in gold if g not in [gm for gm, _ in matches]]

    L = lines.append
    L(f"## {doc}  ({entry['service_name']})")
    L(f"- Grounding: {gnd}/{n_model} = {grate:.0%}")
    L(f"- Precision: {tp}/{n_model} = {precision:.0%}   Recall: {tp}/{n_gold} = {recall:.0%}   **F1 = {f1:.0%}**")
    L(f"- Risk agreement (exact, span-matched): {risk_ok}/{tp} = {ragree:.0%}")
    L(f"- Overall risk: gold {entry['overall_risk']} vs model {m_overall}")
    L(f"- Missed (span): {', '.join(missed) or '-'}")
    L(f"- Over-flagged: {', '.join(overflag) or '-'}")
    L("")
    return dict(doc=doc, grounding=grate, precision=precision, recall=recall,
                f1=f1, risk=ragree)

def main():
    gold = read_json(HERE/"gold_labels.json")
    lines = [f"# ToS Analyzer - STRICT evaluation (span match, threshold {THRESHOLD})\n"]
    rows = [r for r in (score_doc(e, lines) for e in gold["documents"]) if r]
    if rows:
        n=len(rows); lines.append(f"## Summary (n = {n})\n")
        lines.append("| doc | grounding | precision | recall | F1 | risk agree |")
        lines.append("|---|---|---|---|---|---|")
        for r in rows:
            lines.append(f"| {r['doc']} | {r['grounding']:.0%} | {r['precision']:.0%} | "
                         f"{r['recall']:.0%} | {r['f1']:.0%} | {r['risk']:.0%} |")
        avg=lambda k: sum(r[k] for r in rows)/n
        lines.append(f"| avg | {avg('grounding'):.0%} | {avg('precision'):.0%} | "
                     f"{avg('recall'):.0%} | {avg('f1'):.0%} | {avg('risk'):.0%} |")
    out="\n".join(lines)
    (RESULTS/"results_strict.md").write_text(out, encoding="utf-8")
    print(out); print(f"\n[written: {RESULTS/'results_strict.md'}]")

if __name__ == "__main__":
    main()