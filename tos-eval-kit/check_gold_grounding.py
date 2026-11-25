# Grounding check for gold_labels.json against the .txt files beside it.
# Run from inside tos-eval-kit:  python -I check_grounding.py
import json, unicodedata, re, sys, pathlib

BASE = pathlib.Path(__file__).resolve().parent
CORPUS = (BASE / "corpus") if (BASE / "corpus").exists() else BASE

def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    s = s.casefold()
    s = re.sub(r"\s+", " ", s).strip()
    return s

data = json.loads((BASE / "gold_labels.json").read_text(encoding="utf-8"))
docs = data["documents"] if isinstance(data, dict) and "documents" in data else data

total = ok = 0
misses = []
for d in docs:
    src_name = d.get("source_file") or f"{d['doc_id']}.txt"
    src_path = CORPUS / src_name
    if not src_path.exists():
        print(f"\n=== {d['doc_id']}: SKIPPED — {src_name} not found in this folder ===")
        continue
    nsrc = normalize(src_path.read_text(encoding="utf-8"))
    print(f"\n=== {d['doc_id']}  ({len(d['clauses'])} clauses, overall={d['overall_risk']}) ===")
    for c in d["clauses"]:
        total += 1
        g = normalize(c["quote"]) in nsrc
        ok += g
        print(f"  [{'OK ' if g else 'MISS'}] {c['type']:<20} {c.get('risk', c.get('risk_level',''))}")
        if not g:
            misses.append((d["doc_id"], c["type"], c["quote"]))

print(f"\nGROUNDING: {ok}/{total} verbatim ({(100*ok//total) if total else 0}%).")
if misses:
    print("\nMISSES:")
    for doc, t, q in misses:
        print(f"  {doc}/{t}: {q[:90]!r}")
sys.exit(0 if (total and ok == total) else 1)