"""Download and simplify recall records from the CPSC Recalls API.

API docs: https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information
"""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import requests

API_URL = "https://www.saferproducts.gov/RestWebServices/Recall"

# The CPSC server rejects requests without browser-style headers (HTTP 403).
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 Recallens/0.1"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

BROWSER_TIP = (
    "CPSC blocked the download. Backup plan: open this link in your browser, wait for the "
    "text to load, press Cmd+S, save it as data/raw.json, then run\n"
    "  python scripts/fetch_recalls.py --from-file data/raw.json\n"
    "{url}"
)


def _month_starts(start: dt.date, end: dt.date):
    cur = dt.date(start.year, start.month, 1)
    while cur <= end:
        nxt = dt.date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        yield max(cur, start), min(nxt - dt.timedelta(days=1), end)
        cur = nxt


def fetch_range(start: dt.date, end: dt.date, pause: float = 0.5) -> list[dict]:
    """Fetch every recall published between start and end (inclusive), one month at a time."""
    records: dict[int, dict] = {}
    session = requests.Session()
    session.headers.update(HEADERS)
    for a, b in _month_starts(start, end):
        params = {
            "format": "json",
            "RecallDateStart": a.isoformat(),
            "RecallDateEnd": b.isoformat(),
        }
        for attempt in range(3):
            try:
                resp = session.get(API_URL, params=params, timeout=60)
                if resp.status_code == 403:
                    full = requests.Request(
                        "GET", API_URL,
                        params={"format": "json", "RecallDateStart": start.isoformat(),
                                "RecallDateEnd": end.isoformat()},
                    ).prepare().url
                    raise SystemExit(BROWSER_TIP.format(url=full))
                resp.raise_for_status()
                batch = resp.json() or []
                break
            except (requests.RequestException, ValueError) as err:
                if attempt == 2:
                    raise RuntimeError(f"CPSC API failed for {a}..{b}: {err}") from err
                time.sleep(2 * (attempt + 1))
        for rec in batch:
            rid = rec.get("RecallID")
            if rid is not None:
                records[rid] = rec
        print(f"  {a:%Y-%m}: {len(batch)} recalls")
        time.sleep(pause)
    return sorted(records.values(), key=lambda r: r.get("RecallDate") or "", reverse=True)


def _names(items, key="Name"):
    return [i.get(key) for i in (items or []) if isinstance(i, dict) and i.get(key)]


def simplify(rec: dict) -> dict:
    """Keep the fields Recallens uses, in a flat, predictable shape."""
    products = [
        {
            "name": p.get("Name"),
            "description": p.get("Description"),
            "model": p.get("Model"),
            "units": p.get("NumberOfUnits"),
        }
        for p in rec.get("Products") or []
        if isinstance(p, dict)
    ]
    return {
        "recall_id": rec.get("RecallID"),
        "recall_number": rec.get("RecallNumber"),
        "date": (rec.get("RecallDate") or "")[:10],
        "title": rec.get("Title"),
        "url": rec.get("URL"),
        "description": rec.get("Description"),
        "products": products,
        "upcs": _names(rec.get("ProductUPCs"), "UPC"),
        "hazards": _names(rec.get("Hazards")),
        "remedies": _names(rec.get("Remedies")),
        "remedy_options": _names(rec.get("RemedyOptions"), "Option"),
        "manufacturers": _names(rec.get("Manufacturers")),
        "retailers": _names(rec.get("Retailers")),
        "consumer_contact": rec.get("ConsumerContact"),
        "images": [
            {"url": i.get("URL"), "caption": i.get("Caption") or ""}
            for i in rec.get("Images") or []
            if isinstance(i, dict) and i.get("URL")
        ],
    }


def notice_text(r: dict) -> str:
    """Plain-text version of a simplified recall, for the rule extractor."""
    lines = [f"Title: {r['title']}", f"Recall date: {r['date']}", f"Description: {r['description']}"]
    for p in r["products"]:
        lines.append(
            f"Product: {p['name']} | Model field: {p['model'] or '(empty)'} | Units: {p['units']}\n"
            f"Product description: {p['description']}"
        )
    if r["upcs"]:
        lines.append("UPCs: " + ", ".join(r["upcs"]))
    if r["manufacturers"]:
        lines.append("Manufacturers: " + ", ".join(r["manufacturers"]))
    if r["retailers"]:
        lines.append("Sold at: " + "; ".join(r["retailers"]))
    lines.append("Hazard: " + " ".join(r["hazards"]))
    lines.append("Remedy: " + " ".join(r["remedies"]))
    if r["consumer_contact"]:
        lines.append(f"Consumer contact: {r['consumer_contact']}")
    captions = [i["caption"] for i in r["images"] if i["caption"]]
    if captions:
        lines.append("Photo captions: " + " | ".join(captions))
    return "\n".join(lines)


def load(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text())


def save(records: list[dict], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(records, indent=1, ensure_ascii=False))
