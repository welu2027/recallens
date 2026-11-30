"""Match what was read on a label against the Recall Rulebook and decide a verdict.

Verdicts:
  Recalled         - an exact model/UPC match to a recall that covers every unit of that model
  Possible match   - a near match, or an exact match to a recall that only covers some
                     serial numbers / date codes (the user must check those)
  No match found   - nothing matched. This NEVER means the product is safe.
"""

from __future__ import annotations

import difflib
import re

RECALLED, POSSIBLE, NO_MATCH = "Recalled", "Possible match", "No match found"

# Characters that OCR and worn labels commonly confuse.
_CONFUSABLE = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "S": "5", "B": "8", "Z": "2"})


def norm(code: str | None) -> str:
    return re.sub(r"[^A-Z0-9?]", "", (code or "").upper())


def canon(code: str | None) -> str:
    return norm(code).translate(_CONFUSABLE)


def code_score(read_code: str, recall_code: str) -> tuple[float, str]:
    """How well a code read from a label matches a code in a recall (0..1) and why."""
    a, b = norm(read_code), norm(recall_code)
    if len(a) < 3 or len(b) < 3:
        return 0.0, ""
    if a == b:
        return 1.0, "exact"
    if "?" not in a and canon(a) == canon(b):
        return 0.9, "same code, look-alike characters"
    if "?" in a and len(a) == len(b) and all(x == "?" or x == y for x, y in zip(canon(a), canon(b))):
        return 0.8, "matches except unreadable characters"
    if min(len(a), len(b)) >= 4 and (a in b or b in a):
        return 0.85, "one code contains the other"
    ratio = difflib.SequenceMatcher(None, canon(a), canon(b)).ratio()
    if ratio >= 0.85:
        return 0.7, f"similar ({ratio:.0%})"
    return 0.0, ""


def _brand_adjust(read_brand: str | None, recall_brand: str | None) -> float:
    a, b = norm(read_brand), norm(recall_brand)
    if not a or not b:
        return 0.0
    return 0.05 if (a in b or b in a) else -0.15


_STOP = {"RECALL", "RECALLS", "RECALLED", "MODEL", "SERIAL", "CHARGER", "PRODUCT", "MADEINCHINA", "INPUT", "OUTPUT"}


def _words(text: str | None) -> set[str]:
    """Lower-case words of 4+ letters, crudely singularized ('mattresses' -> 'mattresse', 'pads' -> 'pad')."""
    return {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]{4,}", text or "")}


def name_score(reading: dict, entry: dict) -> tuple[float, str]:
    """Fallback for recalls with no model number: same brand (or a name in the title) and same product type.

    Never enough for "Recalled" on its own; it can only produce "Possible match".
    """
    rules = entry["rules"]
    haystack = norm(rules.get("brand")) + " " + norm(entry.get("title"))
    names = [reading.get("brand")] + reading.get("model_numbers", [])
    hit = next(
        (n for n in names if n and len(norm(n)) >= 4 and norm(n) not in _STOP and not norm(n).isdigit()
         and norm(n) in haystack),
        None,
    )
    if not hit:
        return 0.0, ""
    read_type, rule_type = _words(reading.get("product_type")), _words(rules.get("product_type")) | _words(entry.get("title"))
    if read_type and not (read_type & rule_type):
        return 0.0, ""  # same brand, different kind of product (e.g. a charger vs. a recalled power bank)
    if read_type:
        return 0.6, f"same brand/name '{hit}' and product type"
    return 0.5, f"same brand/name '{hit}' (product type unknown)"


def candidates(reading: dict, book: list[dict], top: int = 5) -> list[dict]:
    codes = reading.get("model_numbers", []) + reading.get("serial_numbers", []) + reading.get("date_codes", [])
    upcs = {norm(u) for u in reading.get("upcs", []) if norm(u)}
    found = []
    for entry in book:
        rules = entry["rules"]
        best = (0.0, "", None)
        for version in rules.get("affected", []):
            if upcs & {norm(u) for u in version.get("upcs") or []}:
                best = max(best, (1.0, "UPC match", version), key=lambda t: t[0])
            if version.get("model"):
                for c in codes:
                    s, why = code_score(c, version["model"])
                    if s > best[0]:
                        best = (s, f"{why}: '{c}' vs '{version['model']}'", version)
        if best[0] > 0:
            score = min(1.0, best[0] + _brand_adjust(reading.get("brand"), rules.get("brand")))
            found.append({"entry": entry, "version": best[2], "score": round(score, 3),
                          "code_score": best[0], "why": best[1], "kind": "code"})
            continue
        s, why = name_score(reading, entry)
        if s > 0:
            version = (rules.get("affected") or [None])[0]
            found.append({"entry": entry, "version": version, "score": s, "code_score": 0.0, "why": why, "kind": "name"})
    found.sort(key=lambda c: c["score"], reverse=True)
    return found[:top]


def verdict(reading: dict, book: list[dict]) -> dict:
    cands = candidates(reading, book)
    has_codes = any(reading.get(k) for k in ("model_numbers", "upcs"))
    if not cands:
        retake = (not has_codes) or reading.get("legibility") == "unreadable"
        return {
            "verdict": NO_MATCH,
            "reason": (
                "We couldn't read a model number or UPC. Retake the photo closer to the label."
                if retake
                else "None of the codes on this label match a recall in the rulebook."
            ),
            "retake_photo": retake,
            "candidates": [],
        }
    best = cands[0]
    partial_recall = bool(best["version"] and (best["version"].get("serial_rule") or best["version"].get("date_rule")))
    # "Recalled" needs an exact code/UPC match AND no brand conflict; a brand match can't upgrade a near-match.
    exact = best["code_score"] >= 1.0 and best["score"] >= 0.95
    if exact and not partial_recall:
        v, reason = RECALLED, "The label matches a recalled model."
    elif exact:
        v = POSSIBLE
        reason = "Your model is in a recall that only covers some units. Check the serial number / date code rule below."
    elif best.get("kind") == "name":
        v = POSSIBLE
        reason = ("Same brand and type of product as a recall, but there's no model number to compare. "
                  "Check your item against the photos in the official notice.")
    else:
        v, reason = POSSIBLE, "The label is close to a recalled model but not an exact match. Check the label against the notice."
    return {"verdict": v, "reason": reason, "retake_photo": reading.get("legibility") == "unreadable", "candidates": cands}
