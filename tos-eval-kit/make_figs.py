"""Generate final-report figures from the n=9 evaluation numbers.
Saves PNGs into ./results if that folder exists, else the current folder.
Run from tos-eval-kit:  python make_figs.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

OUT = "results" if os.path.isdir("results") else "."
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "font.family": "DejaVu Sans",
    "axes.spines.top": False, "axes.spines.right": False,
})
BLUE, AMBER, GRAY = "#2166AC", "#D9822B", "#8A8A8A"

# Figure 1: risk confusion matrix
M = np.array([[6, 5, 0], [1, 16, 8], [0, 0, 14]])
labels = ["low", "medium", "high"]
fig, ax = plt.subplots(figsize=(3.7, 3.4))
ax.imshow(M, cmap="Blues")
ax.set_xticks(range(3)); ax.set_xticklabels(labels)
ax.set_yticks(range(3)); ax.set_yticklabels(labels)
ax.set_xlabel("model rating"); ax.set_ylabel("human (gold) rating")
for i in range(3):
    for j in range(3):
        ax.text(j, i, M[i, j], ha="center", va="center",
                color="white" if M[i, j] > M.max() / 2 else "black", fontsize=12)
ax.set_title("Risk rating: human vs model")
fig.text(0.5, 0.02, "weighted κ = 0.73  ·  +0.24 bias  ·  0 extreme errors",
         ha="center", fontsize=8.5, color="#555")
fig.tight_layout(rect=[0, 0.06, 1, 1])
fig.savefig(os.path.join(OUT, "fig1_confusion.png"), dpi=200); plt.close()

# Figure 2: F1 by document category
cats = ["privacy", "social", "ai_search", "gaming", "professional", "fintech"]
f1 = [91, 86, 70, 67, 27, 24]
consumer = {"privacy", "social", "ai_search", "gaming"}
colors = [BLUE if c in consumer else AMBER for c in cats]
hatch = ["" if c in consumer else "///" for c in cats]
fig, ax = plt.subplots(figsize=(5.0, 3.0))
ax.bar(range(len(cats)), f1, color=colors, hatch=hatch, edgecolor="white")
ax.set_xticks(range(len(cats))); ax.set_xticklabels(cats, rotation=20, ha="right")
ax.set_ylabel("F1 (%)"); ax.set_ylim(0, 100)
ax.set_title("Performance by document type")
for i, v in enumerate(f1):
    ax.text(i, v + 2, f"{v}", ha="center", fontsize=10)
ax.legend(handles=[Patch(facecolor=BLUE, label="consumer-facing"),
                   Patch(facecolor=AMBER, hatch="///", label="enterprise / B2B")],
          frameon=False, fontsize=9, loc="upper right")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2_category_f1.png"), dpi=200); plt.close()

# Figure 3: precision vs recall by clause type
types = ["arbitration", "auto_renewal", "class_action_waiver", "content_license",
         "governing_law", "liability", "termination", "data_sharing", "other", "data_collection"]
prec = [100, 100, 75, 73, 67, 64, 55, 50, 35, 20]
rec = [100, 80, 75, 73, 75, 88, 86, 75, 67, 50]
x = np.arange(len(types)); w = 0.4
fig, ax = plt.subplots(figsize=(6.4, 3.2))
ax.bar(x - w / 2, prec, w, color=BLUE, label="precision")
ax.bar(x + w / 2, rec, w, color=GRAY, hatch="///", edgecolor="white", label="recall")
ax.set_xticks(x); ax.set_xticklabels(types, rotation=35, ha="right", fontsize=8)
ax.set_ylabel("%"); ax.set_ylim(0, 105)
ax.set_title("Precision vs recall by clause type")
ax.legend(frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig3_clause_type.png"), dpi=200); plt.close()

# Figure 4: per-document F1, sorted
docs = ["instagram", "duckduckgo", "rockstar", "perplexity", "tiktok",
        "anthropic", "roblox", "linkedin", "paypal"]
docf1 = [100, 91, 78, 74, 74, 67, 56, 27, 24]
fig, ax = plt.subplots(figsize=(5.4, 2.9))
ax.barh(range(len(docs)), docf1, color=BLUE)
ax.set_yticks(range(len(docs))); ax.set_yticklabels(docs, fontsize=9)
ax.invert_yaxis(); ax.set_xlabel("F1 (%)"); ax.set_xlim(0, 100)
ax.set_title("F1 by document")
for i, v in enumerate(docf1):
    ax.text(v + 1, i, f"{v}", va="center", fontsize=8.5)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig4_doc_f1.png"), dpi=200); plt.close()

print(f"Wrote 4 figures into: {os.path.abspath(OUT)}")