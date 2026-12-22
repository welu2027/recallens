"""Why did Recallens miss? Sorts every miss and false alarm from the saved test results by cause.

Reads data/heldout_results.json (label test) and data/nolabel_results.json (no-label test) and
re-runs the matching step on the saved label readings (no AI calls, no cost) to see which recalls
came close. Writes research/error_analysis.md.

Example:
    python scripts/error_analysis.py
"""

import difflib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import match  # noqa: E402

book = json.loads(Path("data/rulebook.json").read_text())
by_id = {e["recall_id"]: e for e in book}


def last_run(path):
    data = json.loads(Path(path).read_text())
    return data[-1] if isinstance(data, list) and data and "results" in data[-1] else {"results": data}


def codes_read(read):
    return [c for k in ("model_numbers", "upcs") for c in read.get(k) or []]


def notice_codes(entry):
    out = []
    for v in entry["rules"].get("affected", []):
        out += [v["model"]] if v.get("model") else []
        out += v.get("upcs") or []
    return out


def label_cause(r):
    """One cause per miss, checked in order."""
    rid, read = r["recall_id"], r.get("read") or {}
    if not r.get("in_rulebook", True) or rid not in by_id:
        return "Recall not in the rulebook yet"
    entry = by_id[rid]
    out = match.verdict(read, book)
    cand_ids = [c["entry"]["recall_id"] for c in out["candidates"]]
    if rid in cand_ids[1:]:
        return "Right recall found, but another recall ranked above it"
    if out["verdict"] != match.NO_MATCH and cand_ids and cand_ids[0] != rid:
        return "Flagged a different recall"
    ours, theirs = codes_read(read), notice_codes(entry)
    if not ours and not (read.get("serial_numbers") or read.get("date_codes")):
        return "Photo showed no code the AI could read"
    if not theirs:
        return "Notice lists no model number or UPC to compare against"
    if not ours:
        return "Photo showed only a serial or date code, no model number"
    best = max((difflib.SequenceMatcher(None, match.canon(a), match.canon(b)).ratio() for a in ours for b in theirs),
               default=0)
    if best >= 0.6:
        return "Code read with a mistake (close to the notice's code, not close enough)"
    return "Code on the photo isn't one the notice lists"


lab = last_run("data/heldout_results.json")
pos = [r for r in lab["results"] if "hit" in r]
neg = [r for r in lab["results"] if "false_alarm" in r]
misses = [r for r in pos if not r["hit"]]
causes = Counter(label_cause(r) for r in misses)
legib = Counter((r.get("legibility") or "?") for r in misses)

md = ["# Why Recallens missed: error analysis", "",
      "Every miss from the latest held-out runs, sorted into one cause each. The matching step was re-run on "
      "the AI's saved readings of each photo (no new AI calls), using the current rulebook.", "",
      f"## Label photos: {len(misses)} misses out of {len(pos)} recalled products", "",
      "| Cause | Misses |", "|---|---|"]
md += [f"| {c} | {n} |" for c, n in causes.most_common()]
md += ["", "How legible the AI said the missed photos were: "
       + ", ".join(f"{k} {v}" for k, v in legib.most_common()) + ".", ""]
alarms = [r for r in neg if r["false_alarm"]]
md += [f"**False alarms:** {len(alarms)}/{len(neg)} ordinary labels."]
for r in alarms:
    out = match.verdict(r.get("read") or {}, book)
    why = out["candidates"][0]["why"] if out["candidates"] else "?"
    title = out["candidates"][0]["entry"]["title"] if out["candidates"] else "?"
    md.append(f"- `{r['negative']}` was flagged as *{title}* ({why}).")
md.append("")
md += ["### Each label miss", "", "| Recall | Cause | What the AI read | Legibility |", "|---|---|---|---|"]
for r in misses:
    read = r.get("read") or {}
    got = ", ".join(codes_read(read) + (read.get("serial_numbers") or []) + (read.get("date_codes") or [])) or "nothing"
    md.append(f"| {r['title'][:70]} | {label_cause(r)} | {got[:60]} | {read.get('legibility') or '?'} |")

if Path("data/nolabel_results.json").exists():
    nl = last_run("data/nolabel_results.json")
    rows = nl["results"]
    npos = [r for r in rows if "hit" in r]
    nerr = [r for r in rows if "error" in r and "negative" not in r]
    nneg = [r for r in rows if "false_alarm" in r]
    nmiss = [r for r in npos if not r["hit"]]
    c2 = Counter()
    for r in nmiss:
        if r["wrong_recall"]:
            c2["Flagged a different recall"] += 1
        elif not r["in_shortlist"]:
            c2["Image search didn't put the right recall in the shortlist of 6"] += 1
        else:
            c2["Right recall was in the shortlist, but the AI wasn't confident enough to say so"] += 1
    md += ["", f"## No-label photos: {len(nmiss)} misses out of {len(npos)} scored recalled products", ""]
    if nerr:
        md += [f"{len(nerr)} more photos crashed instead of being scored (the AI's reply was cut off). "
               "Those are left out of every number here.", ""]
    md += ["| Cause | Misses |", "|---|---|"] + [f"| {c} | {n} |" for c, n in c2.most_common()]
    ranks = Counter(r["rank"] for r in npos if r.get("rank"))
    md += ["", "Where the right recall sat in the image-search shortlist (1 = closest look-alike): "
           + ", ".join(f"#{k}: {ranks[k]}" for k in sorted(ranks)) + f"; not in the shortlist: "
           f"{sum(1 for r in npos if not r['in_shortlist'])}.", "",
           f"**False alarms:** {sum(r['false_alarm'] for r in nneg)}/{len(nneg)} ordinary products."]

Path("research/error_analysis.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
