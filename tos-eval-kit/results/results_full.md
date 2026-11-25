# ToS Analyzer — extended evaluation
n = 9 documents, 65 gold clauses.
## 1. Grounding and ablation
- With grounding gate (model output): **88/88 = 100%** quotes verbatim.
- (No `<doc>.raw.json` found — see make_raw.md to produce the ablation number.)

## 2. Per-document (strict span match)
| doc | model | gold | matched | precision | recall | F1 | risk agree |
|---|---|---|---|---|---|---|---|
| perplexity | 10 | 9 | 7 | 70% | 78% | 74% | 86% |
| instagram | 9 | 9 | 9 | 100% | 100% | 100% | 100% |
| anthropic | 11 | 7 | 6 | 55% | 86% | 67% | 17% |
| tiktok | 10 | 9 | 7 | 70% | 78% | 74% | 71% |
| roblox | 11 | 7 | 5 | 45% | 71% | 56% | 100% |
| rockstar | 10 | 8 | 7 | 70% | 88% | 78% | 86% |
| linkedin | 10 | 5 | 2 | 20% | 40% | 27% | 50% |
| paypal | 11 | 6 | 2 | 18% | 33% | 24% | 50% |
| duckduckgo | 6 | 5 | 5 | 83% | 100% | 91% | 40% |
| **avg/total** | 88 | 65 | 50 | **57%** | **77%** | **65%** | **72%** |

## 3a. By risk level
| gold risk | gold clauses | found (recall) |
|---|---|---|
| low | 13 | 11/13 = 85% |
| medium | 34 | 25/34 = 74% |
| high | 18 | 14/18 = 78% |

## 3b. By clause type
| type | gold | matched | model emitted | recall | precision |
|---|---|---|---|---|---|
| other | 12 | 8 | 23 | 67% | 35% |
| content_license | 11 | 8 | 11 | 73% | 73% |
| liability | 8 | 7 | 11 | 88% | 64% |
| governing_law | 8 | 6 | 9 | 75% | 67% |
| termination | 7 | 6 | 11 | 86% | 55% |
| auto_renewal | 5 | 4 | 4 | 80% | 100% |
| arbitration | 4 | 4 | 4 | 100% | 100% |
| class_action_waiver | 4 | 3 | 4 | 75% | 75% |
| data_sharing | 4 | 3 | 6 | 75% | 50% |
| data_collection | 2 | 1 | 5 | 50% | 20% |

## 3c. By document category
| category | model | gold | matched | precision | recall | F1 |
|---|---|---|---|---|---|---|
| ai_search | 21 | 16 | 13 | 62% | 81% | 70% |
| fintech | 11 | 6 | 2 | 18% | 33% | 24% |
| gaming | 21 | 15 | 12 | 57% | 80% | 67% |
| privacy | 6 | 5 | 5 | 83% | 100% | 91% |
| professional | 10 | 5 | 2 | 20% | 40% | 27% |
| social | 19 | 18 | 16 | 84% | 89% | 86% |

## 4. Over-flagging on ABSENT clause types (false-positive test)
- **linkedin**: model flagged `governing_law`, which the gold marks as absent — over-flag.

## 5. Risk confusion matrix (matched clauses: gold rows, model cols)
| gold \\ model | low | medium | high |
|---|---|---|---|
| low | 6 | 5 | 0 |
| medium | 1 | 16 | 8 |
| high | 0 | 0 | 14 |

Exact risk agreement over matched clauses: **72%**.

## 6. Advanced risk metrics (chance-corrected, ordinal)
- Raw agreement: 72% (chance-inflated; shown for reference only)
- Cohen's kappa (unweighted): **0.56** (moderate)
- Linear weighted kappa: **0.64** (substantial)
- **Quadratic weighted kappa: 0.73** (substantial) — headline ordinal agreement metric
- Mean signed error (model - human): **+0.24** severity levels (over-rates on average)
- Mean absolute error: **0.28** severity levels
- Disagreements: 14 adjacent (off-by-one), 0 extreme (low<->high). No extreme errors — the model is never catastrophically wrong on severity.
