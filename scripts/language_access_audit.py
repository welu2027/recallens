"""Language-access audit: how many CPSC recall notices are published in Spanish?

CPSC publishes a Spanish recall notice under cpsc.gov/es/Noticias/<year>/<same slug as the English
notice in /Recalls/<year>/>. For each recall this checks that address (and /es/Recalls/ as a fallback)
and counts it only if the description itself is in Spanish, not just the Spanish site template.
Before counting anything it checks known Spanish notices, and stops if the method can't see them,
so a broken method can't report 0%. Writes research/language_access_data.md.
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

# Phrases from the body of a Spanish notice (the site template alone doesn't contain them).
SPANISH = ("retiro del mercado abarca", "Los consumidores deben", "dejar de usar", "se vendi", "por un precio de",
           "Número del retiro")
# Spanish notices found by hand (Dec 2026); the method must recognize these before its numbers count.
KNOWN_SPANISH = [
    "https://www.cpsc.gov/es/Noticias/2025/IcyBreeze-Cooling-Recalls-Portable-Misting-Fans-Due-to-Fire-Hazard",
    "https://www.cpsc.gov/es/Noticias/2025/Dorel-Home-Furnishings-Recalls-Cosco-2-Step-Kitchen-Steppers-Due-to-Fall-and-Injury-Hazards",
    "https://www.cpsc.gov/es/Noticias/2025/Viewrail-Recalls-Electronic-LED-Modules-used-with-Floating-Stairs-and-Rails-Due-to-Fire-Hazard",
]

p = argparse.ArgumentParser()
p.add_argument("--since", default="2016-01-01")
p.add_argument("--workers", type=int, default=6)
args = p.parse_args()

recalls = [r for r in cpsc.load("data/recalls.json") if (r.get("date") or "") >= args.since and r.get("url")]
kids = {e["recall_id"] for e in json.loads(Path("data/rulebook.json").read_text()) if e["rules"].get("for_children")}
session = requests.Session()
session.headers.update(cpsc.HEADERS)


def is_spanish(url):
    """True/False for a page that answered, None if CPSC couldn't be reached; plus the HTTP status."""
    try:
        resp = session.get(url, timeout=30)
    except requests.RequestException:
        return None, "unreachable"
    if resp.status_code != 200:
        return False, resp.status_code
    return sum(resp.text.count(w) for w in SPANISH) >= 3, 200


def candidates(english_url):
    path = urlparse(english_url).path  # /Recalls/2025/<slug>
    parts = path.strip("/").split("/")
    if len(parts) >= 3 and parts[0].lower() == "recalls":
        yield f"https://www.cpsc.gov/es/Noticias/{parts[1]}/{'/'.join(parts[2:])}"
    yield f"https://www.cpsc.gov/es{path}"


statuses = defaultdict(int)


def spanish(r):
    seen_any = False
    for url in candidates(r["url"]):
        es, status = is_spanish(url)
        statuses[status] += 1
        if es:
            return r, True
        seen_any = seen_any or es is not None
    return r, (False if seen_any else None)


check = [is_spanish(u) for u in KNOWN_SPANISH]
if sum(1 for es, _ in check if es) < 2:
    msg = ("Method check failed: the audit couldn't recognize known Spanish recall notices "
           f"({[s for _, s in check]}). No numbers were written.")
    Path("research/language_access_data.md").write_text("# Spanish versions of CPSC recall notices\n\n" + msg + "\n")
    raise SystemExit(msg)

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
md += ["", "Method: for each English notice at cpsc.gov/Recalls/<year>/<slug>, the audit opens "
       "cpsc.gov/es/Noticias/<year>/<slug> (and cpsc.gov/es/Recalls/... as a fallback). A recall counts as available "
       "in Spanish only if that page's description is written in Spanish. Before counting, the audit confirmed it "
       f"recognizes {sum(1 for es, _ in check if es)}/{len(KNOWN_SPANISH)} Spanish notices found by hand. "
       "Responses seen: " + ", ".join(f"{k}: {v}" for k, v in sorted(statuses.items(), key=lambda kv: str(kv[0]))) + ". "
       "Other languages weren't checked because CPSC doesn't publish recall notices in them."]
Path("research").mkdir(exist_ok=True)
Path("research/language_access_data.md").write_text("\n".join(md))
print("\n".join(md))
