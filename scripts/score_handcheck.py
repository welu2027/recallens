"""Compare your hand labels in research/handcheck.csv with the AI's, and report agreement.

Writes research/handcheck_results.md: overall agreement, Cohen's kappa (agreement beyond chance),
a confusion table, the model-number accuracy, and every disagreement for you to look at.
"""

import csv
import json
from collections import Counter
from pathlib import Path

CLASSES = ["label", "label_plus_website", "needs_packaging_or_receipt", "by_appearance", "unclear"]
key = json.loads(Path("research/handcheck_key.json").read_text())
rows = [r for r in csv.DictReader(Path("research/handcheck.csv").open(encoding="utf-8")) if r["your_checkability"].strip()]
if not rows:
    raise SystemExit("Fill in the your_checkability column first.")

pairs = [(r["your_checkability"].strip(), key[r["recall_id"]]["checkability"], r) for r in rows]
bad = [h for h, _, _ in pairs if h not in CLASSES]
if bad:
    raise SystemExit(f"Unknown labels {set(bad)}; use one of {CLASSES}")
n = len(pairs)
agree = sum(h == a for h, a, _ in pairs)
ph, pa = Counter(h for h, _, _ in pairs), Counter(a for _, a, _ in pairs)
pe = sum(ph[c] * pa[c] for c in CLASSES) / (n * n)
kappa = (agree / n - pe) / (1 - pe) if pe < 1 else 1.0
models = [r["models_correct"].strip().upper()[:1] for _, _, r in pairs if r["models_correct"].strip()]

md = ["# Hand-check of the Recall Rulebook", "",
      f"{n} randomly sampled recalls (stratified by the AI's label), checked blind against the official notice.", "",
      f"- **Checkability agreement:** {agree}/{n} ({agree / n:.0%}); Cohen's kappa {kappa:.2f}",
      f"- **Model numbers correct:** {models.count('Y')}/{len(models)}" if models else "- Model numbers: not checked", "",
      "| Human \\ AI | " + " | ".join(CLASSES) + " |", "|---|" + "---|" * len(CLASSES)]
for h in CLASSES:
    md.append(f"| {h} | " + " | ".join(str(sum(1 for x, a, _ in pairs if x == h and a == c)) for c in CLASSES) + " |")
md += ["", "## Disagreements", ""]
md += [f"- {r['title']} (recall {r['recall_id']}): you said **{h}**, AI said **{a}** ({key[r['recall_id']]['reason']})"
       + (f". Note: {r['notes']}" if r["notes"] else "") for h, a, r in pairs if h != a]
Path("research/handcheck_results.md").write_text("\n".join(md))
print("\n".join(md))
