"""Does Recallens know when it can't tell? Accuracy vs. how often it answers.

For each confidence threshold, Recallens "answers" (Recalled / Possible match) only when its
confidence is at least the threshold, and otherwise says it can't tell. We report:
  coverage  = share of recalled products it still answers for
  precision = share of its answers that point to the right recall (false alarms on ordinary
              products and wrong recalls count against it)
A tool that knows its limits keeps precision high as coverage drops.

Reads data/heldout_results.json (label photos) and data/nolabel_results.json (no-label photos);
writes research/calibration.md and research/calibration.png.
"""

import json
from pathlib import Path

THRESHOLDS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0]


def rows(path: str):
    p = Path(path)
    if not p.exists():
        return []
    runs = json.loads(p.read_text())
    if isinstance(runs, list) and runs and "results" in runs[0]:
        return [r for run in runs for r in run["results"] if "error" not in r]
    return runs


def curve(results, conf_key: str, answered_fn):
    pos = [r for r in results if "hit" in r]
    neg = [r for r in results if "false_alarm" in r]
    out = []
    for t in THRESHOLDS:
        ans_pos = [r for r in pos if answered_fn(r) and (r.get(conf_key) or 0) >= t]
        ans_neg = [r for r in neg if r.get("false_alarm") and (r.get(conf_key) or 0) >= t]
        correct = sum(r["hit"] for r in ans_pos)
        answered = len(ans_pos) + len(ans_neg)
        out.append({"threshold": t, "coverage": correct / len(pos) if pos else 0.0,
                    "precision": correct / answered if answered else 1.0,
                    "answered": answered, "correct": correct, "false_alarms": len(ans_neg)})
    return out, len(pos), len(neg)


sets = {
    "Label photos": (rows("data/heldout_results.json"), "score", lambda r: r["verdict"] != "No match found"),
    "No-label photos": (rows("data/nolabel_results.json"), "confidence", lambda r: r["verdict"] == "Possible match"),
}
md = ["# Does Recallens know when it can't tell?", "",
      "Coverage: share of recalled products it answers for correctly. Precision: share of its answers that are "
      "right (false alarms and wrong recalls count against it). Each row only answers at or above the threshold.", ""]
curves = {}
for name, (res, key, fn) in sets.items():
    if not res:
        md += [f"## {name}", "", "No results yet.", ""]
        continue
    c, n_pos, n_neg = curve(res, key, fn)
    curves[name] = c
    md += [f"## {name} ({n_pos} recalled, {n_neg} ordinary, pooled over runs)", "",
           "| Threshold | Coverage | Precision | Answers | Correct | False alarms |", "|---|---|---|---|---|---|"]
    md += [f"| {r['threshold']:.2f} | {r['coverage']:.0%} | {r['precision']:.0%} | {r['answered']} | {r['correct']} | "
           f"{r['false_alarms']} |" for r in c]
    md.append("")
Path("research").mkdir(exist_ok=True)
Path("research/calibration.md").write_text("\n".join(md))
try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5.5, 4))
    for name, c in curves.items():
        ax.plot([r["coverage"] for r in c], [r["precision"] for r in c], marker="o", label=name)
    ax.set_xlabel("Coverage (recalled products answered correctly)")
    ax.set_ylabel("Precision (answers that are right)")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.3)
    ax.legend()
    ax.set_title("Answering less often, but more reliably")
    fig.tight_layout()
    fig.savefig("research/calibration.png", dpi=160)
except ImportError:
    pass
print("\n".join(md))
