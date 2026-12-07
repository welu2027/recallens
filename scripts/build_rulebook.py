"""Turn recall notices into the Recall Rulebook (data/rulebook.json) and print checkability stats.

Example:
    python scripts/build_rulebook.py            # every recall, 8 at a time (~10 min, ~$5)
    python scripts/build_rulebook.py --limit 60 # just the 60 newest
Reruns skip recalls already in the rulebook, so you can grow it a batch at a time.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc, rules  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--out", default="data/rulebook.json")
p.add_argument("--limit", type=int, default=None, help="max total recalls in the rulebook")
p.add_argument("--workers", type=int, default=8, help="notices sent to the model at once")
args = p.parse_args()

book = rules.build(cpsc.load(args.recalls), args.out, limit=args.limit, workers=args.workers)

for label, kids in (("All recalls", False), ("Kids' products", True)):
    s = rules.summarize(book, children_only=kids)
    print(f"\n{label}: {s['recalls']} in rulebook")
    for k, pct in s["percent"].items():
        print(f"  {pct:5.1f}%  {rules.CHECKABILITY[k]}")
    print(f"  => {s['checkable_from_product']}% checkable from the product itself")

Path("data/rulebook_summary.json").write_text(
    json.dumps({"all": rules.summarize(book), "kids": rules.summarize(book, children_only=True)}, indent=1)
)
