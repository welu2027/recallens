"""My saved items: products a user wants rechecked whenever new recalls come in.

No accounts and no server-side storage. The list lives in the page's link (?saved=...),
so bookmarking the page (or adding it to the phone's home screen) saves it. Each visit
rechecks every saved item against the current rulebook, which is refreshed daily.
Only what was read on the label is saved: never the photo.
"""

from __future__ import annotations

import base64
import datetime as dt
import json

from . import match

MAX_ITEMS = 12


def item_from_reading(reading: dict, verdict: str, today: dt.date | None = None) -> dict:
    """Compact record of one checked product (keys kept short so the link stays short)."""
    return {
        "b": (reading.get("brand") or "")[:40],
        "t": (reading.get("product_type") or "")[:40],
        "m": [m[:30] for m in (reading.get("model_numbers") or [])[:3]],
        "u": [u[:20] for u in (reading.get("upcs") or [])[:2]],
        "s": (today or dt.date.today()).isoformat(),
        "v": verdict,
    }


def label(item: dict) -> str:
    name = " ".join(x for x in (item.get("b"), item.get("t")) if x) or "Saved item"
    return name + (f" ({', '.join(item['m'])})" if item.get("m") else "")


def to_reading(item: dict) -> dict:
    return {"brand": item.get("b") or None, "product_type": item.get("t") or None,
            "model_numbers": list(item.get("m") or []), "serial_numbers": [], "date_codes": [],
            "upcs": list(item.get("u") or []), "legibility": "clear"}


def recheck(item: dict, book: list[dict]) -> dict:
    """Match a saved item against today's rulebook. No AI call, so it's free and instant."""
    return match.verdict(to_reading(item), book)


def encode(items: list[dict]) -> str:
    raw = json.dumps(items[-MAX_ITEMS:], separators=(",", ":"), ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode(text: str | None) -> list[dict]:
    if not text:
        return []
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        items = json.loads(raw)
    except Exception:
        return []
    return [i for i in items if isinstance(i, dict)][-MAX_ITEMS:] if isinstance(items, list) else []


def add(items: list[dict], item: dict) -> list[dict]:
    """Add an item, replacing an earlier save of the same product."""
    key = (item.get("b", "").lower(), tuple(item.get("m") or []), tuple(item.get("u") or []))
    kept = [i for i in items if (i.get("b", "").lower(), tuple(i.get("m") or []), tuple(i.get("u") or [])) != key]
    return (kept + [item])[-MAX_ITEMS:]
