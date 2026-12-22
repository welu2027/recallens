"""Compare Recallens with simpler ways of checking a recall, on the same held-out photos.

Uses the AI's saved readings of each label photo (data/heldout_results.json), so it makes no new
AI calls: every method sees exactly the same text read off the same photos.

Label photos:
  1. Exact code lookup: what a careful parent can do by typing the model number into a recall
     search. A hit only if a code read off the label is exactly a code listed in a recall.
  2. Brand + product search: search recalls by brand and product type and take the top result.
  3. Recallens without the brand/product fallback (codes only, with look-alike characters).
  4. Recallens (full).
No-label photos (data/nolabel_results.json):
  5. Image search alone: the closest-looking recall photo is the answer.
  6. Recallens: image search shortlist, then the AI compares and may say "no match".

Writes research/baselines.md.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import match  # noqa: E402

book = json.loads(Path("data/rulebook.json").read_text())


def last_run(path):
    data = json.loads(Path(path).read_text())
    return data[-1] if isinstance(data, list) and data and "results" in data[-1] else {"results": data}


def codes(read):
    return [c for k in ("model_numbers", "upcs") for c in read.get(k) or []]


EXACT_INDEX = {}
for e in book:
    for v in e["rules"].get("affected", []):
        for c in ([v["model"]] if v.get("model") else []) + (v.get("upcs") or []):
            if len(match.norm(c)) >= 3:
                EXACT_INDEX.setdefault(match.norm(c), []).append(e["recall_id"])


def exact_lookup(read):
    for c in codes(read):
        ids = EXACT_INDEX.get(match.norm(c))
        if ids:
            return ids[0]
    return None


def words(t):
    return {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]{4,}", t or "")}


def keyword_search(read):
    q = words(read.get("brand")) | words(read.get("product_type"))
    if not q:
        return None
    best, best_n = None, 0
    for e in book:
        n = len(q & (words(e["title"]) | words(e["rules"].get("brand"))))
        if n > best_n:
            best, best_n = e["recall_id"], n
    return best


def codes_only(read):
    cands = [c for c in match.candidates(read, book) if c["kind"] == "code"]
    return cands[0]["entry"]["recall_id"] if cands else None


def full(read):
    out = match.verdict(read, book)
    return out["candidates"][0]["entry"]["recall_id"] if out["verdict"] != match.NO_MATCH else None


lab = last_run("data/heldout_results.json")["results"]
pos = [r for r in lab if "hit" in r]
neg = [r for r in lab if "false_alarm" in r]
methods = [("Exact code lookup (type the model number into a recall search)", exact_lookup),
           ("Brand + product keyword search, top result", keyword_search),
           ("Recallens, codes only (no brand/product fallback)", codes_only),
           ("Recallens (full)", full)]

md = ["# Recallens vs. simpler methods", "",
      "Same held-out photos for every method. Label methods all use the AI's saved reading of each photo, "
      "so the only difference is how that reading is matched to recalls. A catch means the right recall is the "
      "answer; a false alarm means an ordinary product was flagged as recalled.", "",
      f"Matching is re-run on the current rulebook ({len(book)} recalls), which has grown since the photos were read, "
      "so the full Recallens row can differ by one or two from the original run in RESULTS.md.", "",
      f"## Label photos ({len(pos)} recalled, {len(neg)} ordinary)", "",
      "| Method | Caught | False alarms |", "|---|---|---|"]
for name, fn in methods:
    caught = sum(fn(r.get("read") or {}) == r["recall_id"] for r in pos)
    alarms = sum(fn(r.get("read") or {}) is not None for r in neg)
    md.append(f"| {name} | {caught}/{len(pos)} ({caught / len(pos):.0%}) | {alarms}/{len(neg)} |")

if Path("data/nolabel_results.json").exists():
    rows = last_run("data/nolabel_results.json")["results"]
    npos = [r for r in rows if "hit" in r]
    nneg = [r for r in rows if "false_alarm" in r]
    top1 = sum(1 for r in npos if r.get("rank") == 1)
    caught = sum(r["hit"] for r in npos)
    alarms = sum(r["false_alarm"] for r in nneg)
    md += ["", f"## Photos of the whole product, no label ({len(npos)} recalled, {len(nneg)} ordinary)", "",
           "| Method | Caught | False alarms |", "|---|---|---|",
           f"| Image search alone (closest-looking recall photo is the answer) | {top1}/{len(npos)} "
           f"({top1 / max(len(npos), 1):.0%}) | {len(nneg)}/{len(nneg)} (it always returns a closest photo) |",
           f"| Recallens (image search shortlist of 6, then the AI compares) | {caught}/{len(npos)} "
           f"({caught / max(len(npos), 1):.0%}) | {alarms}/{len(nneg)} |"]
    md += ["", "Image search alone always names *some* recall, so every ordinary product would be flagged. "
           "The AI comparison step is what lets Recallens say \"no match\"."]

Path("research/baselines.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
