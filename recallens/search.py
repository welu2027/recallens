"""Search the rulebook by words (brand, product, model number). No AI call, so it's free."""

from __future__ import annotations

import datetime as dt
import re

from .match import norm


def _haystack(entry: dict) -> str:
    rules = entry.get("rules", {})
    models = " ".join(v.get("model") or "" for v in rules.get("affected", []))
    return " ".join([entry.get("title") or "", rules.get("brand") or "", rules.get("product_type") or "", models]).lower()


def search(book: list[dict], query: str, kids_only: bool = False, limit: int = 20) -> list[dict]:
    """Entries containing every word of the query (model numbers also match without dashes/spaces)."""
    words = [w for w in re.findall(r"[\w-]+", (query or "").lower()) if len(w) >= 2]
    if not words:
        return []
    hits = []
    for e in book:
        if kids_only and not e["rules"].get("for_children"):
            continue
        hay = _haystack(e)
        flat = norm(hay)
        if all(w in hay or (len(norm(w)) >= 3 and norm(w) in flat) for w in words):
            hits.append(e)
    hits.sort(key=lambda e: e.get("date") or "", reverse=True)
    return hits[:limit]


def recent(book: list[dict], days: int = 30, kids_only: bool = False, today: dt.date | None = None) -> list[dict]:
    """Recalls announced in the last `days` days, newest first."""
    cutoff = ((today or dt.date.today()) - dt.timedelta(days=days)).isoformat()
    rows = [e for e in book if (e.get("date") or "") >= cutoff and (not kids_only or e["rules"].get("for_children"))]
    return sorted(rows, key=lambda e: e.get("date") or "", reverse=True)
