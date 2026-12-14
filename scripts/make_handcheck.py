"""Pick a random, stratified sample of rulebook entries for a blind human check.

Writes research/handcheck.csv WITHOUT the AI's answers (so the person checking isn't influenced)
and research/handcheck_key.json with the AI's answers, for score_handcheck.py. Fill in the
"your_checkability" and "models_correct" columns by reading each official notice.

Example:
    python scripts/make_handcheck.py --per-class 12
"""

import argparse
import csv
import json
import random
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--rulebook", default="data/rulebook.json")
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--per-class", type=int, default=12)
p.add_argument("--seed", type=int, default=7)
p.add_argument("--force", action="store_true")
args = p.parse_args()

out_csv, out_key = Path("research/handcheck.csv"), Path("research/handcheck_key.json")
if out_csv.exists() and not args.force:
    raise SystemExit(f"{out_csv} exists; don't redraw a sample you've started checking (use --force if unused).")

book = json.loads(Path(args.rulebook).read_text())
urls = {r["recall_id"]: r.get("url") for r in json.loads(Path(args.recalls).read_text())}
rng = random.Random(args.seed)
by_class: dict[str, list] = {}
for e in sorted(book, key=lambda e: e["recall_id"]):
    by_class.setdefault(e["rules"].get("checkability", "unclear"), []).append(e)
sample = []
for cls, entries in sorted(by_class.items()):
    sample += rng.sample(entries, min(args.per_class, len(entries)))
rng.shuffle(sample)

Path("research").mkdir(exist_ok=True)
with out_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["n", "recall_id", "title", "notice_url", "ai_models_found",
                "your_checkability", "models_correct", "notes"])
    for i, e in enumerate(sample, 1):
        models = "; ".join(v.get("model") or "" for v in e["rules"].get("affected", []) if v.get("model"))[:200]
        w.writerow([i, e["recall_id"], e["title"], urls.get(e["recall_id"], ""), models, "", "", ""])
out_key.write_text(json.dumps({str(e["recall_id"]): {
    "checkability": e["rules"].get("checkability"), "reason": e["rules"].get("checkability_reason"),
    "for_children": e["rules"].get("for_children")} for e in sample}, indent=1))
print(f"Wrote {len(sample)} rows to {out_csv} (AI answers kept separately in {out_key})")
