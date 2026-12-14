"""Score Recallens on real photos.

Positives: CPSC's own recall photos that show a label. For each, Recallens reads the photo and
searches the whole rulebook; a "catch" means the right recall is the top result, as
Recalled or Possible match.

Negatives (optional): a folder of label photos of products that are NOT recalled (labels from
around your house). A "false alarm" is any Recalled / Possible match.

Examples:
    python scripts/evaluate.py --n 10 --negatives my_labels/                         # tuning set (week 1)
    python scripts/evaluate.py --split data/test_split.json --negatives my_labels/ --runs 3   # held-out set

With --split, results are also appended to RESULTS.md (date, code version, model, score range over runs).
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc, label, llm, match  # noqa: E402

KEYWORDS = ("label", "model", "serial", "date code", "lot", "tag", "marking")
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".heic", ".webp"}

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--rulebook", default="data/rulebook.json")
p.add_argument("--n", type=int, default=10, help="tuning mode: number of recall photos")
p.add_argument("--split", default=None, help="frozen held-out set from make_split.py")
p.add_argument("--negatives", default=None, help="folder of non-recalled label photos")
p.add_argument("--runs", type=int, default=1, help="repeat the whole test and report the range")
p.add_argument("--out", default=None, help="default: data/eval_results.json (tuning) or data/heldout_results.json")
p.add_argument("--any-image", action="store_true",
               help="tuning mode: also test recalls whose photos have no label caption")
args = p.parse_args()
out_path = Path(args.out or ("data/heldout_results.json" if args.split else "data/eval_results.json"))

session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
CACHE = Path("data/photo_cache")


def download(url: str) -> bytes:
    """Fetch a CPSC photo once (cached on disk, git-ignored); CPSC blocks requests that don't look like a browser."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + Path(url.split("?")[0]).suffix[:5])
    if f.exists():
        return f.read_bytes()
    status, ctype = None, ""
    for attempt in range(3):
        resp = session.get(url, timeout=30)
        status, ctype = resp.status_code, resp.headers.get("Content-Type", "")
        if status == 200 and ctype.startswith("image"):
            f.write_bytes(resp.content)
            return resp.content
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"couldn't download photo (HTTP {status}, {ctype or 'no content type'})")


recalls = {r["recall_id"]: r for r in cpsc.load(args.recalls)}
book = json.loads(Path(args.rulebook).read_text())
in_book = {e["recall_id"] for e in book}
titles = {e["recall_id"]: e["title"] for e in book}

if args.split:
    split = json.loads(Path(args.split).read_text())
    tests = [(t["recall_id"], t.get("title") or titles.get(t["recall_id"], ""), t["image"]) for t in split["positives"]]
else:
    tests = []
    for entry in book:
        r = recalls.get(entry["recall_id"])
        if not r:
            continue
        imgs = [i for i in r["images"] if any(k in i["caption"].lower() for k in KEYWORDS)]
        if not imgs and args.any_image:
            imgs = r["images"][-1:]
        if imgs:
            tests.append((entry["recall_id"], entry["title"], imgs[0]["url"]))
    tests = tests[: args.n]

negatives = []
if args.negatives:
    if not Path(args.negatives).is_dir():
        print(f"Folder '{args.negatives}' not found: create it inside recallens/ and add your label photos.")
    else:
        negatives = [f for f in sorted(Path(args.negatives).iterdir()) if f.suffix.lower() in PHOTO_EXT]

print(f"Testing {len(tests)} recall photos" + (f" and {len(negatives)} non-recalled labels" if negatives else "")
      + f", {args.runs} run(s)")
missing = [t for t in tests if t[0] not in in_book]
if missing:
    print(f"Note: {len(missing)} test recalls aren't in the rulebook yet; they count as misses. "
          "Build the full rulebook first for a fair score.")

all_runs = []
for run in range(1, args.runs + 1):
    results, caught, alarms, errors = [], 0, 0, 0
    for rid, title, url in tests:
        try:
            reading = label.read([download(url)])
            out = match.verdict(reading, book)
        except Exception as err:
            errors += 1
            print(f"  ERROR {title[:60]}: {err}")
            continue
        top = [c["entry"]["recall_id"] for c in out["candidates"][:1]]
        hit = out["verdict"] != match.NO_MATCH and rid in top
        caught += hit
        top_score = out["candidates"][0]["score"] if out["candidates"] else 0.0
        results.append({"recall_id": rid, "title": title, "image": url, "read": reading,
                        "verdict": out["verdict"], "hit": hit, "in_rulebook": rid in in_book,
                        "score": top_score, "legibility": reading.get("legibility"),
                        "top_id": top[0] if top else None})
        print(f"  run {run} {'CAUGHT' if hit else 'missed'}  {out['verdict']:15s} {title[:60]}")
    for f in negatives:
        try:
            reading = label.read([f.read_bytes()])
        except Exception as err:
            errors += 1
            print(f"  ERROR {f.name}: {err}")
            continue
        out = match.verdict(reading, book)
        alarm = out["verdict"] != match.NO_MATCH
        alarms += alarm
        results.append({"negative": f.name, "read": reading, "verdict": out["verdict"], "false_alarm": alarm,
                        "score": out["candidates"][0]["score"] if out["candidates"] else 0.0,
                        "legibility": reading.get("legibility")})
        print(f"  run {run} {'FALSE ALARM' if alarm else 'ok'}  {f.name}")
    n_pos = sum(1 for r in results if "hit" in r)
    n_neg = sum(1 for r in results if "false_alarm" in r)
    all_runs.append({"run": run, "caught": caught, "positives": n_pos, "false_alarms": alarms,
                     "negatives": n_neg, "errors": errors, "results": results})
    print(f"Run {run}: recalled items caught {caught}/{n_pos}; false alarms {alarms}/{n_neg}")

out_path.write_text(json.dumps(all_runs if args.runs > 1 or args.split else all_runs[0]["results"],
                               indent=1, ensure_ascii=False))


def rng(key):
    vals = [r[key] for r in all_runs]
    return f"{min(vals)}" if min(vals) == max(vals) else f"{min(vals)}-{max(vals)}"


n_pos, n_neg = all_runs[0]["positives"], all_runs[0]["negatives"]
summary = f"Recalled items caught: {rng('caught')}/{n_pos}" + (f" · False alarms: {rng('false_alarms')}/{n_neg}" if n_neg else "")
print("\n" + summary + (f"  (range over {args.runs} runs)" if args.runs > 1 else ""))

if args.split:
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception:
        commit = "?"
    log = Path("RESULTS.md")
    if not log.exists():
        log.write_text("# Results log\n\nHeld-out test set: `data/test_split.json` (frozen; tuning recalls excluded). "
                       "Each row is one evaluation; ranges are over repeated runs of the same photos.\n\n"
                       "| Date | Code | Model | Rulebook | Caught (held-out) | False alarms | Runs |\n"
                       "|---|---|---|---|---|---|---|\n")
    with log.open("a") as fh:
        fh.write(f"| {dt.date.today().isoformat()} | `{commit}` | {os.getenv('RECALLENS_MODEL', llm.DEFAULT_MODEL)} | "
                 f"{len(book)} recalls | {rng('caught')}/{n_pos} | "
                 f"{rng('false_alarms') + '/' + str(n_neg) if n_neg else 'n/a'} | {args.runs} |\n")
    print(f"Appended to RESULTS.md; full details in {out_path}")
