"""Freeze a held-out test set BEFORE looking at any results on it.

Picks recalls whose CPSC photos show a label, leaving out every recall already used for tuning
(the ones in data/eval_results.json from week 1). Writes data/test_split.json. Commit that file
before you run evaluate.py on it, so anyone can see the test set wasn't changed after the fact.

Example:
    python scripts/make_split.py --n 50
"""

import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc  # noqa: E402

KEYWORDS = ("label", "model", "serial", "date code", "lot", "tag", "marking")

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--tuning", default="data/eval_results.json", help="results from the tuning runs")
p.add_argument("--out", default="data/test_split.json")
p.add_argument("--n", type=int, default=50)
p.add_argument("--seed", type=int, default=2026)
p.add_argument("--force", action="store_true", help="overwrite an existing split (don't, once you've used it)")
args = p.parse_args()

if Path(args.out).exists() and not args.force:
    sys.exit(f"{args.out} already exists. A frozen test set must not change; pass --force only if it was never used.")

tuning_ids = set()
if Path(args.tuning).exists():
    tuning_ids = {r["recall_id"] for r in json.loads(Path(args.tuning).read_text()) if "recall_id" in r}

pool = []
for r in cpsc.load(args.recalls):
    if r["recall_id"] in tuning_ids:
        continue
    imgs = [i for i in r["images"] if any(k in i["caption"].lower() for k in KEYWORDS)]
    if imgs:
        pool.append({"recall_id": r["recall_id"], "title": r["title"], "image": imgs[0]["url"]})

pool.sort(key=lambda x: x["recall_id"])  # stable order, so the same seed always picks the same set
picked = random.Random(args.seed).sample(pool, min(args.n, len(pool)))
Path(args.out).write_text(json.dumps({
    "created": dt.date.today().isoformat(),
    "seed": args.seed,
    "rule": "CPSC recall photos whose caption mentions a label/model/serial/date code; tuning recalls excluded",
    "excluded_tuning_ids": sorted(tuning_ids),
    "positives": picked,
}, indent=1, ensure_ascii=False))
print(f"Froze {len(picked)} held-out recall photos (from {len(pool)} eligible, {len(tuning_ids)} tuning recalls excluded) "
      f"-> {args.out}. Commit it before running evaluate.py --split {args.out}")
