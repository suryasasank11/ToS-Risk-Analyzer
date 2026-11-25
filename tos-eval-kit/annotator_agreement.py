"""
annotator_agreement.py  —  inter-annotator agreement on risk levels.

WHY: your gold is labeled by 3 people. A grader will ask "how reliable is that
ground truth?" This computes Cohen's kappa (pairwise) and Fleiss' kappa (all three)
on the low/medium/high risk ratings. It is a real Human-AI Interaction metric and
directly supports the "human role" part of the rubric.

HOW: you need EACH annotator's independent labels, not just the merged gold.
Create one file per annotator, same shape, listing the SAME clauses in the SAME
order with that person's risk rating:

    annot_surya.json, annot_supreeth.json, annot_iffath.json

Each file:
    {"ratings": ["high","high","medium","low", ...]}   # one risk per clause, same order for all 3

Then:  python -I annotator_agreement.py annot_surya.json annot_supreeth.json annot_iffath.json
"""
from __future__ import annotations
import json, sys, itertools, pathlib
from collections import Counter

LABELS = ["low", "medium", "high"]

def cohen_kappa(a, b):
    assert len(a) == len(b) and a, "rating lists must be same nonzero length"
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca.get(l, 0)/n) * (cb.get(l, 0)/n) for l in LABELS)
    return (po - pe) / (1 - pe) if pe != 1 else 1.0

def fleiss_kappa(matrix):
    # matrix: rows = items, each row = {label: count_of_raters}
    n_items = len(matrix)
    n_raters = sum(matrix[0].values())
    p_j = {l: sum(row.get(l, 0) for row in matrix) / (n_items * n_raters) for l in LABELS}
    Pe = sum(v*v for v in p_j.values())
    Pi = []
    for row in matrix:
        s = sum(c*(c-1) for c in row.values())
        Pi.append(s / (n_raters*(n_raters-1)))
    Pbar = sum(Pi) / n_items
    return (Pbar - Pe) / (1 - Pe) if Pe != 1 else 1.0

def interpret(k):
    if k < 0.2: return "slight"
    if k < 0.4: return "fair"
    if k < 0.6: return "moderate"
    if k < 0.8: return "substantial"
    return "almost perfect"

def main():
    paths = sys.argv[1:]
    if len(paths) < 2:
        sys.exit("Pass 2 or 3 annotator files, e.g.:\n"
                 "  python -I annotator_agreement.py annot_surya.json annot_supreeth.json annot_iffath.json")
    names = [pathlib.Path(p).stem for p in paths]
    ratings = [json.loads(pathlib.Path(p).read_text(encoding="utf-8"))["ratings"] for p in paths]
    L = len(ratings[0])
    assert all(len(r) == L for r in ratings), "all annotators must rate the same number of clauses"

    print(f"{L} clauses, {len(paths)} annotators.\n")
    print("Pairwise Cohen's kappa:")
    for (i, j) in itertools.combinations(range(len(paths)), 2):
        k = cohen_kappa(ratings[i], ratings[j])
        print(f"  {names[i]:<12} vs {names[j]:<12}  κ = {k:.2f}  ({interpret(k)})")

    if len(paths) >= 3:
        matrix = []
        for idx in range(L):
            row = Counter(r[idx] for r in ratings)
            matrix.append(row)
        fk = fleiss_kappa(matrix)
        print(f"\nFleiss' kappa (all {len(paths)}):  κ = {fk:.2f}  ({interpret(fk)})")

    # majority exact agreement
    full = sum(1 for idx in range(L) if len(set(r[idx] for r in ratings)) == 1)
    print(f"\nAll annotators agreed exactly on {full}/{L} = {full/L:.0%} of clauses.")

if __name__ == "__main__":
    main()
