"""Freeze the held-out set for no-label matching BEFORE seeing any results on it.

Each test item is one recall with at least two CPSC photos among those indexed: one photo is the
query ("a parent's photo of the product") and is hidden from the index during the test, and the
recall's other photos stay in the index as the thing to find. Product views are preferred as
queries over label close-ups. Recalls used for tuning or in the label test set are left out.

Example:
    python scripts/make_nolabel_split.py --n 100
"""

import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc  # noqa: E402

LABELISH = ("label", "model", "serial", "date code", "lot", "tag", "marking", "code")

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--rulebook", default="data/rulebook.json")
p.add_argument("--label-split", default="data/test_split.json")
p.add_argument("--out", default="data/nolabel_split.json")
p.add_argument("--n", type=int, default=100)
p.add_argument("--per-recall", type=int, default=2, help="must match build_photo_index.py")
p.add_argument("--seed", type=int, default=2026)
p.add_argument("--force", action="store_true")
args = p.parse_args()

if Path(args.out).exists() and not args.force:
    sys.exit(f"{args.out} already exists. A frozen test set must not change.")

in_book = {e["recall_id"] for e in json.loads(Path(args.rulebook).read_text())}
skip = set()
if Path(args.label_split).exists():
    ls = json.loads(Path(args.label_split).read_text())
    skip |= set(ls.get("excluded_tuning_ids", [])) | {x["recall_id"] for x in ls.get("positives", [])}

pool = []
for r in cpsc.load(args.recalls):
    imgs = r["images"][: args.per_recall]
    if r["recall_id"] not in in_book or r["recall_id"] in skip or len(imgs) < 2:
        continue
    product_views = [i for i, im in enumerate(imgs) if not any(k in im["caption"].lower() for k in LABELISH)]
    q = product_views[0] if product_views else 0
    pool.append({"recall_id": r["recall_id"], "title": r["title"], "query_key": f"{r['recall_id']}_{q}",
                 "query_url": imgs[q]["url"], "query_caption": imgs[q]["caption"]})

pool.sort(key=lambda x: x["recall_id"])
picked = random.Random(args.seed).sample(pool, min(args.n, len(pool)))
Path(args.out).write_text(json.dumps({
    "created": dt.date.today().isoformat(), "seed": args.seed,
    "rule": "recalls with >=2 indexed CPSC photos; query photo hidden from the index; tuning and label-test recalls excluded",
    "positives": picked}, indent=1, ensure_ascii=False))
print(f"Froze {len(picked)} no-label test items (from {len(pool)} eligible) -> {args.out}")
