"""The Recall Rulebook: turn each recall notice into rules a program can check."""

from __future__ import annotations

import json
from pathlib import Path

from . import cpsc, llm

CHECKABILITY = {
    "label": "Checkable from codes printed on the product",
    "label_plus_website": "Needs the product's codes plus a lookup on the company's site",
    "needs_packaging_or_receipt": "Needs the box, packaging or receipt (usually gone for used items)",
    "by_appearance": "Checkable by recognizing the product (every unit, or a banned product type)",
    "unclear": "Not enough information to tell which units are affected",
}

PROMPT = """You are extracting machine-checkable rules from a U.S. CPSC recall notice.

Read the notice and return ONLY a JSON object with these keys:
- "brand": brand name on the product, or null
- "product_type": short generic name, e.g. "power bank", "baby bouncer"
- "for_children": true if the product is made for or mainly used by children under 12
- "affected": list of affected versions, each an object with:
    "model": model number exactly as written, or null
    "upcs": list of UPC strings for this version (may be empty)
    "serial_rule": text describing which serial numbers are affected, or null if all are
    "date_rule": text describing affected date codes / manufacture dates, or null if all are
- "identifiers_on_product": list of identifiers the notice says are printed ON the product itself
   (e.g. "model number", "serial number", "date code"); empty if none are mentioned
- "label_location": where those identifiers are on the product, or null
- "checkability": exactly one of
   "label"  (a person holding only the product can tell if theirs is affected, using printed codes),
   "label_plus_website" (printed codes plus a lookup on the company's site are needed),
   "needs_packaging_or_receipt" (identifying affected units needs the box, packaging, receipt or purchase info),
   "by_appearance" (all units of a recognizable product, or a whole banned product type),
   "unclear" (the notice doesn't say how to tell)
- "checkability_reason": one sentence
- "hazard": one short sentence
- "what_to_do": one or two short sentences telling a consumer what to do now

Copy model numbers exactly; never invent them. Use only what the notice says.

NOTICE:
{notice}
"""


def extract(recall: dict) -> dict:
    data = llm.ask_json(PROMPT.format(notice=cpsc.notice_text(recall)), max_tokens=4000)
    if data.get("checkability") not in CHECKABILITY:
        data["checkability"] = "unclear"
    data["affected"] = [a for a in data.get("affected") or [] if isinstance(a, dict)]
    return data


def build(recalls: list[dict], out_path: str | Path, limit: int | None = None, workers: int = 1) -> list[dict]:
    """Extract rules for each recall, reusing anything already in out_path (so reruns are cheap).

    workers > 1 sends several notices to the model at once (8 turns a ~1 hour run into ~10 minutes).
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from threading import Lock

    out_path = Path(out_path)
    book = {e["recall_id"]: e for e in (json.loads(out_path.read_text()) if out_path.exists() else [])}
    todo = [r for r in recalls if r["recall_id"] not in book and not cpsc.is_junk(r.get("title"))]
    if limit is not None:
        todo = todo[: max(0, limit - len(book))]
    lock, done, failed = Lock(), 0, 0
    first_error = None

    def one(r):
        return r, extract(r)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(one, r) for r in todo]
        for fut in as_completed(futures):
            try:
                r, rules = fut.result()
            except Exception as err:  # keep going; report at the end
                failed += 1
                first_error = first_error or f"{type(err).__name__}: {err}"
                if failed <= 5:
                    print(f"  FAILED: {type(err).__name__}: {err}")
                continue
            with lock:
                book[r["recall_id"]] = {"recall_id": r["recall_id"], "title": r["title"], "date": r["date"], "rules": rules}
                done += 1
                print(f"  [{done}/{len(todo)}] {r['title'][:70]} -> {rules['checkability']}")
                if done % 20 == 0:
                    _write(book, out_path)
    _write(book, out_path)
    if failed:
        print(f"{failed} recalls failed; rerun the same command to retry just those.")
    if todo and done == 0:
        raise SystemExit(f"Every recall failed, so nothing was added. First error: {first_error}")
    return list(book.values())


def _write(book: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(book.values(), key=lambda e: e.get("date") or "", reverse=True)
    out_path.write_text(json.dumps(rows, indent=1, ensure_ascii=False))


def summarize(book: list[dict], children_only: bool = False) -> dict:
    rows = [e for e in book if not children_only or e["rules"].get("for_children")]
    counts = {k: 0 for k in CHECKABILITY}
    for e in rows:
        counts[e["rules"].get("checkability", "unclear")] += 1
    n = len(rows) or 1
    return {
        "recalls": len(rows),
        "counts": counts,
        "percent": {k: round(100 * v / n, 1) for k, v in counts.items()},
        "checkable_from_product": round(100 * (counts["label"] + counts["by_appearance"]) / n, 1),
    }
