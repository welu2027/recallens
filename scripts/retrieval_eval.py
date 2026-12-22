"""How often does image search find the right recall, and how deep does the shortlist need to be?

For each held-out no-label photo (data/nolabel_split.json; its own photo hidden from the index),
records where the right recall ranks among the closest-looking recall photos. No AI calls: only
the image-embedding model runs. Writes research/retrieval.md.

Example:
    python scripts/retrieval_eval.py
"""

import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import appearance, cpsc  # noqa: E402

DEPTH = 50
KS = (1, 3, 6, 12, 24, 50)
split = json.loads(Path("data/nolabel_split.json").read_text())["positives"]
session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})


def photo(url):
    for attempt in range(3):
        r = session.get(url, timeout=30)
        if r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image"):
            return r.content
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"couldn't download {url}")


ranks, errors = [], 0
for t in split:
    try:
        found = appearance.retrieve(photo(t["query_url"]), top=DEPTH, exclude_photos={t["query_key"]})
    except Exception as err:
        errors += 1
        print(f"  ERROR {t['title'][:60]}: {err}")
        continue
    ids = [rid for rid, _, _ in found]
    rank = ids.index(t["recall_id"]) + 1 if t["recall_id"] in ids else None
    ranks.append(rank)
    print(f"  rank {rank or '>' + str(DEPTH):>4}  {t['title'][:60]}")

n = len(ranks)
md = ["# Image search: how deep does the shortlist need to be?", "",
      f"{n} held-out product photos (each photo's own copy hidden from the index; {errors} couldn't be downloaded). "
      f"Image model: `{appearance.MODEL}`. The app currently shows the AI a shortlist of {appearance.TOP_K}.", "",
      "| Shortlist size | Right recall in the shortlist |", "|---|---|"]
for k in KS:
    hit = sum(1 for r in ranks if r and r <= k)
    md.append(f"| {k} | {hit}/{n} ({hit / max(n, 1):.0%}) |")
md += ["", "A bigger shortlist gives the AI more chances to find the right recall, but costs more per check "
       "(each candidate is one more photo for the AI to compare)."]
Path("research/retrieval.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
