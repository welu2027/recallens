"""Score no-label matching on the frozen held-out set and on ordinary products.

Positives (data/nolabel_split.json): for each recall, one CPSC photo is the query and is hidden
from the index; a "catch" means the right recall comes back as a Possible match. Retrieval is also
scored on its own: is the right recall among the shortlist the AI gets to compare?

Negatives (data/negatives/products): photos of ordinary products of the same kinds; a "false
alarm" is any Possible match.

Example:
    python scripts/evaluate_nolabel.py --runs 3
"""

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import appearance, cpsc, llm, match  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--rulebook", default="data/rulebook.json")
p.add_argument("--split", default="data/nolabel_split.json")
p.add_argument("--negatives", default="data/negatives/products")
p.add_argument("--runs", type=int, default=1)
p.add_argument("--limit", type=int, default=None)
p.add_argument("--out", default="data/nolabel_results.json")
args = p.parse_args()

book = json.loads(Path(args.rulebook).read_text())
split = json.loads(Path(args.split).read_text())["positives"][: args.limit]
negs = sorted(Path(args.negatives).glob("*.jpg")) if Path(args.negatives).is_dir() else []
session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
cache: dict[str, bytes] = {}


def photo(url: str) -> bytes:
    if url not in cache:
        for attempt in range(3):
            r = session.get(url, timeout=30)
            if r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image"):
                cache[url] = r.content
                break
            time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"couldn't download {url}")
    return cache[url]


runs = []
for run in range(1, args.runs + 1):
    rows = []
    for t in split:
        try:
            out = appearance.verdict(photo(t["query_url"]), book, exclude_photos={t["query_key"]})
        except Exception as err:
            rows.append({"recall_id": t["recall_id"], "error": str(err)})
            print(f"  ERROR {t['title'][:60]}: {err}")
            continue
        top = out["candidates"][0]["entry"]["recall_id"] if out["candidates"] else None
        hit = out["verdict"] == match.POSSIBLE and top == t["recall_id"]
        in_short = t["recall_id"] in out.get("shortlist", [])
        rows.append({"recall_id": t["recall_id"], "title": t["title"], "verdict": out["verdict"], "hit": hit,
                     "wrong_recall": out["verdict"] == match.POSSIBLE and top != t["recall_id"],
                     "in_shortlist": in_short, "rank": out.get("shortlist", []).index(t["recall_id"]) + 1 if in_short else None,
                     "confidence": out.get("confidence", 0.0), "method": out.get("method")})
        print(f"  run {run} {'CAUGHT' if hit else 'missed'}  shortlist={'yes' if in_short else 'no '} "
              f"conf={out.get('confidence', 0):.2f} {t['title'][:55]}")
    for f in negs:
        try:
            out = appearance.verdict(f.read_bytes(), book)
        except Exception as err:
            rows.append({"negative": f.name, "error": str(err)})
            continue
        alarm = out["verdict"] == match.POSSIBLE
        rows.append({"negative": f.name, "verdict": out["verdict"], "false_alarm": alarm,
                     "confidence": out.get("confidence", 0.0),
                     "flagged_recall": out["candidates"][0]["entry"]["title"] if alarm else None})
        print(f"  run {run} {'FALSE ALARM' if alarm else 'ok'}  {f.name}")
    pos = [r for r in rows if "hit" in r]
    neg = [r for r in rows if "false_alarm" in r]
    summary = {"run": run, "caught": sum(r["hit"] for r in pos), "positives": len(pos),
               "in_shortlist": sum(r["in_shortlist"] for r in pos),
               "wrong_recall": sum(r["wrong_recall"] for r in pos),
               "false_alarms": sum(r["false_alarm"] for r in neg), "negatives": len(neg),
               "errors": sum("error" in r for r in rows)}
    runs.append({**summary, "results": rows})
    print(f"Run {run}: caught {summary['caught']}/{summary['positives']} "
          f"(right recall shortlisted {summary['in_shortlist']}), false alarms {summary['false_alarms']}/{summary['negatives']}")

Path(args.out).write_text(json.dumps(runs, indent=1, ensure_ascii=False))


def rng(k):
    v = [r[k] for r in runs]
    return str(min(v)) if min(v) == max(v) else f"{min(v)}-{max(v)}"


n_pos, n_neg = runs[0]["positives"], runs[0]["negatives"]
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
log = Path("RESULTS.md")
header = ("\n## No-label matching (photo of the whole product)\n\nHeld-out set: `data/nolabel_split.json` "
          "(the query photo is hidden from the index). Negatives: ordinary products from Wikimedia Commons.\n\n"
          "| Date | Code | Model | Image model | Caught | Right recall shortlisted | Wrong recall flagged | False alarms | Runs |\n"
          "|---|---|---|---|---|---|---|---|---|\n")
text = log.read_text() if log.exists() else "# Results log\n"
if "## No-label matching" not in text:
    text += header
text += (f"| {dt.date.today().isoformat()} | `{commit}` | {os.getenv('RECALLENS_MODEL', llm.DEFAULT_MODEL)} | "
         f"{appearance.MODEL.split('/')[-1]} | {rng('caught')}/{n_pos} | {rng('in_shortlist')}/{n_pos} | "
         f"{rng('wrong_recall')}/{n_pos} | {rng('false_alarms')}/{n_neg} | {len(runs)} |\n")
log.write_text(text)
print("Appended to RESULTS.md")
