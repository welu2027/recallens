"""Screen hand-collected secondhand listings for recalled products (see research/SECONDHAND_PROTOCOL.md).

Reads research/listings.csv; for each listing, reads codes in its photos, searches the title, and
compares the main photo by appearance. Writes research/secondhand_results.csv (with an empty
"verified" column for you) and research/secondhand_summary.md.
"""

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import appearance, match, search  # noqa: E402

LISTINGS = Path("research/listings.csv")
OUT = Path("research/secondhand_results.csv")
book = json.loads(Path("data/rulebook.json").read_text())
if not LISTINGS.exists():
    raise SystemExit(f"Create {LISTINGS} first (see research/SECONDHAND_PROTOCOL.md).")

rows = list(csv.DictReader(LISTINGS.open(encoding="utf-8")))
results = []
for r in rows:
    files = [Path("research/listings") / f.strip() for f in (r.get("photo_files") or "").split(";") if f.strip()]
    photos = [f.read_bytes() for f in files if f.exists()]
    out = {"listing_id": r["listing_id"], "platform": r.get("platform", ""), "search_term": r.get("search_term", ""),
           "photos": len(photos), "codes_visible": False, "verdict": match.NO_MATCH, "method": "",
           "matched_recall": "", "recall_id": "", "title_search_hits": 0, "verified": ""}
    text = f"{r.get('title', '')} {r.get('description', '')}"
    out["model_number_in_text"] = bool(re.search(r"\b(?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{3,}\b", text))
    out["title_search_hits"] = len(search.search(book, r.get("title", ""), limit=50)) if r.get("title") else 0
    if photos:
        try:
            reading, res = appearance.check_photo(photos[:3], book)
            out["codes_visible"] = bool(reading.get("model_numbers") or reading.get("upcs"))
            out["verdict"], out["method"] = res["verdict"], res.get("method", "")
            if res["candidates"]:
                out["matched_recall"] = res["candidates"][0]["entry"]["title"]
                out["recall_id"] = res["candidates"][0]["entry"]["recall_id"]
        except Exception as err:
            out["method"] = f"error: {err}"
    results.append(out)
    print(f"  {out['listing_id']}: {out['verdict']} {out['matched_recall'][:60]}")

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()) if results else ["listing_id"])
    w.writeheader()
    w.writerows(results)
n = len(results) or 1
flag = [x for x in results if x["verdict"] != match.NO_MATCH]
md = ["# Secondhand-market audit (screening, before your verification)", "",
      f"- Listings: {len(results)}",
      f"- Model number written in the title/description: {sum(x['model_number_in_text'] for x in results)} ({sum(x['model_number_in_text'] for x in results) / n:.0%})",
      f"- Codes readable in the photos: {sum(x['codes_visible'] for x in results)} ({sum(x['codes_visible'] for x in results) / n:.0%})",
      f"- Flagged for review (Possible match or Recalled): {len(flag)}", "",
      "Verify every flagged listing against the official notice before reporting it (fill in `verified`)."]
Path("research/secondhand_summary.md").write_text("\n".join(md))
print("\n".join(md))
