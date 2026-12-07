"""Download CPSC recalls into data/recalls.json (merging with what's already there).

Examples:
    python scripts/fetch_recalls.py --start 2024-01-01
    python scripts/fetch_recalls.py --from-file data/raw.json   # a file saved from your browser
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--start", default="2024-01-01")
p.add_argument("--end", default=dt.date.today().isoformat())
p.add_argument("--from-file", default=None, help="CPSC API JSON saved from a browser")
p.add_argument("--out", default="data/recalls.json")
args = p.parse_args()

if args.from_file:
    raw = json.loads(Path(args.from_file).read_text(encoding="utf-8-sig"))
else:
    raw = cpsc.fetch_range(dt.date.fromisoformat(args.start), dt.date.fromisoformat(args.end))

# Merge with earlier runs so a rerun only adds what was missing.
merged = {r["recall_id"]: r for r in (cpsc.load(args.out) if Path(args.out).exists() else [])}
before = len(merged)
for r in raw:
    if isinstance(r, dict) and r.get("RecallID") and r.get("Title") and not cpsc.is_junk(r.get("Title")):
        merged[r["RecallID"]] = cpsc.simplify(r)
merged.pop(None, None)
merged = {k: v for k, v in merged.items() if not cpsc.is_junk(v.get("title"))}
recalls = sorted(merged.values(), key=lambda r: r["date"] or "", reverse=True)
cpsc.save(recalls, args.out)
with_images = sum(1 for r in recalls if r["images"])
print(f"Saved {len(recalls)} recalls ({len(recalls) - before} new, {with_images} with photos) to {args.out}")
