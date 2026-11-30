"""Score Recallens on real photos.

Positives: CPSC's own recall photos that show a label (caption mentions label / model /
serial / date code). For each, Recallens reads the photo and searches the whole rulebook;
a "catch" means the right recall comes back as Recalled or Possible match.

Negatives (optional): a folder of label photos of products that are NOT recalled (take 10
photos of labels around your house). A "false alarm" is any Recalled / Possible match.

Example:
    python scripts/evaluate.py --n 10 --negatives my_labels/
"""

import argparse
import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc, label, match  # noqa: E402

KEYWORDS = ("label", "model", "serial", "date code", "lot", "tag", "marking")

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--rulebook", default="data/rulebook.json")
p.add_argument("--n", type=int, default=10)
p.add_argument("--negatives", default=None, help="folder of non-recalled label photos")
p.add_argument("--out", default="data/eval_results.json")
p.add_argument("--any-image", action="store_true",
               help="also test recalls whose photos have no label caption (harder: may not show codes)")
args = p.parse_args()

session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})


def download(url: str) -> bytes:
    """Fetch a CPSC photo; CPSC blocks requests that don't look like a browser."""
    status, ctype = None, ""
    for attempt in range(3):
        resp = session.get(url, timeout=30)
        status, ctype = resp.status_code, resp.headers.get("Content-Type", "")
        if status == 200 and ctype.startswith("image"):
            return resp.content
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"couldn't download photo (HTTP {status}, {ctype or 'no content type'})")


recalls = {r["recall_id"]: r for r in cpsc.load(args.recalls)}
book = json.loads(Path(args.rulebook).read_text())

tests = []
for entry in book:
    r = recalls.get(entry["recall_id"])
    if not r:
        continue
    imgs = [i for i in r["images"] if any(k in i["caption"].lower() for k in KEYWORDS)]
    if not imgs and args.any_image:
        imgs = r["images"][-1:]  # last photo is often the label close-up
    if imgs:
        tests.append((entry, imgs[0]))
tests = tests[: args.n]
print(f"Testing {len(tests)} recall photos that show a label")
if not tests:
    print("No label photos found in the rulebook's recalls. Grow the rulebook, or rerun with --any-image.")

results, caught = [], 0
for entry, img in tests:
    try:
        data = download(img["url"])
        reading = label.read([data])
        out = match.verdict(reading, book)
    except Exception as err:
        print(f"  ERROR {entry['title'][:60]}: {err}")
        continue
    top_ids = [c["entry"]["recall_id"] for c in out["candidates"][:1]]
    hit = out["verdict"] != match.NO_MATCH and entry["recall_id"] in top_ids
    caught += hit
    results.append({"recall_id": entry["recall_id"], "title": entry["title"], "image": img["url"],
                    "read": reading, "verdict": out["verdict"], "hit": hit})
    print(f"  {'CAUGHT' if hit else 'missed'}  {out['verdict']:15s} {entry['title'][:60]}")
    time.sleep(0.3)

false_alarms, negatives = 0, 0
if args.negatives and not Path(args.negatives).is_dir():
    print(f"\nFolder '{args.negatives}' not found: create it inside recallens/ and add your label photos.")
    args.negatives = None
if args.negatives:
    for f in sorted(Path(args.negatives).iterdir()):
        if f.suffix.lower() not in {".jpg", ".jpeg", ".png", ".heic", ".webp"}:
            continue
        try:
            reading = label.read([f.read_bytes()])
        except Exception as err:
            print(f"  ERROR {f.name}: {err}")
            continue
        negatives += 1
        out = match.verdict(reading, book)
        alarm = out["verdict"] != match.NO_MATCH
        false_alarms += alarm
        results.append({"negative": f.name, "read": reading, "verdict": out["verdict"], "false_alarm": alarm})
        print(f"  {'FALSE ALARM' if alarm else 'ok'}  {f.name}")

Path(args.out).write_text(json.dumps(results, indent=1, ensure_ascii=False))
n = len([r for r in results if "hit" in r])
print(f"\nRecalled items caught: {caught}/{n}" + (f" ({100 * caught / n:.0f}%)" if n else ""))
if args.negatives:
    print(f"False alarms on non-recalled labels: {false_alarms}/{negatives}")
