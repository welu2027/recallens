"""Language-access audit: how many CPSC recall notices are published in Spanish?

For each recall, checks whether a Spanish version exists at cpsc.gov/es/<same path> and is actually
in Spanish (not the English page served at a Spanish address). Writes research/language_access_data.md.
Runs on GitHub Actions (CPSC blocks many other hosts). No AI calls.

Example:
    python scripts/language_access_audit.py --since 2016-01-01
"""

import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc  # noqa: E402

SPANISH = ("Riesgo", "Remedio", "retiro", "Retiro", "Consumidores", "Unidades", "Detalles del retiro")

p = argparse.ArgumentParser()
p.add_argument("--since", default="2016-01-01")
p.add_argument("--workers", type=int, default=6)
args = p.parse_args()

recalls = [r for r in cpsc.load("data/recalls.json") if (r.get("date") or "") >= args.since and r.get("url")]
kids = {e["recall_id"] for e in json.loads(Path("data/rulebook.json").read_text()) if e["rules"].get("for_children")}
session = requests.Session()
session.headers.update(cpsc.HEADERS)


def spanish(r):
    path = urlparse(r["url"]).path
    try:
        resp = session.get(f"https://www.cpsc.gov/es{path}", timeout=30)
    except requests.RequestException:
        return r, None
    if resp.status_code != 200:
        return r, False
    text = resp.text
    return r, sum(text.count(w) for w in SPANISH) >= 5


by_year, by_year_kids = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
unknown = 0
with ThreadPoolExecutor(max_workers=args.workers) as pool:
    for r, es in pool.map(spanish, recalls):
        if es is None:
            unknown += 1
            continue
        y = r["date"][:4]
        by_year[y][0] += es
        by_year[y][1] += 1
        if r["recall_id"] in kids:
            by_year_kids[y][0] += es
            by_year_kids[y][1] += 1

tot = [sum(v[0] for v in by_year.values()), sum(v[1] for v in by_year.values())]
tk = [sum(v[0] for v in by_year_kids.values()), sum(v[1] for v in by_year_kids.values())]
md = ["# Spanish versions of CPSC recall notices (measured)", "",
      f"Checked {tot[1]} recalls since {args.since} ({unknown} couldn't be reached).", "",
      f"- **All recalls with a Spanish version:** {tot[0]}/{tot[1]} ({tot[0] / max(tot[1], 1):.0%})",
      f"- **Children's products:** {tk[0]}/{tk[1]} ({tk[0] / max(tk[1], 1):.0%})", "",
      "| Year | All recalls in Spanish | Children's products in Spanish |", "|---|---|---|"]
for y in sorted(by_year):
    a, k = by_year[y], by_year_kids[y]
    md.append(f"| {y} | {a[0]}/{a[1]} ({a[0] / max(a[1], 1):.0%}) | {k[0]}/{k[1]} ({k[0] / max(k[1], 1):.0%}) |")
md += ["", "Method: a recall counts as available in Spanish if cpsc.gov/es plus the same page path returns a page "
       "with Spanish recall wording. Other languages weren't checked because CPSC doesn't publish recall notices in them."]
Path("research").mkdir(exist_ok=True)
Path("research/language_access_data.md").write_text("\n".join(md))
print("\n".join(md))
