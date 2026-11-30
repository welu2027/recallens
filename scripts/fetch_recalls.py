"""Download CPSC recalls into data/recalls.json.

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
raw = sorted(raw, key=lambda r: r.get("RecallDate") or "", reverse=True)
recalls = [cpsc.simplify(r) for r in raw]
cpsc.save(recalls, args.out)
with_images = sum(1 for r in recalls if r["images"])
print(f"Saved {len(recalls)} recalls ({with_images} with photos) to {args.out}")
