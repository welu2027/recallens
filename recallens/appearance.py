"""No-label matching: find recalls that look like a product photo, then have the AI compare them.

Step 1, retrieval: an image-embedding model turns every CPSC recall photo into a vector (built
ahead of time by scripts/build_photo_index.py). The user's photo is embedded the same way, and the
recalls whose photos are most similar come back as candidates. If the image model isn't available
(for example, a small host runs out of memory), the AI describes the product in words and the
rulebook is searched for the same brand and product type instead.

Step 2, verification: the AI sees the user's photo next to each candidate's recall photo and
says whether one shows the same product (same design and details, not just the same kind of item).

The verdict is never "Recalled": a look-alike can only be a "Possible match", shown next to the
recall photo so the person can compare. "No match found" never means safe.
"""

from __future__ import annotations

import io
import os
from functools import lru_cache
from pathlib import Path

from . import llm, match, search

INDEX = Path("data/photo_index.npz")
THUMBS = Path("data/thumbs")
MODEL = os.getenv("RECALLENS_IMAGE_MODEL", "nomic-ai/nomic-embed-vision-v1.5-Q")
TOP_K = 6
MIN_CONFIDENCE = 0.7

DESCRIBE_PROMPT = """This photo shows a consumer product (possibly in a secondhand listing or screenshot).
Return ONLY a JSON object:
- "brand": brand name if visible or clearly recognizable, else null
- "product_type": short generic name, e.g. "baby lounger", "6-drawer dresser", "power bank"
- "keywords": up to 6 short words that would appear in a recall title for this product
- "for_children": true if made for children
"""

COMPARE_PROMPT = """You are checking whether a product might be a recalled product.

Image 1 is a photo of the user's product. Images 2 to {n_plus_1} are official CPSC photos of
recalled products, labeled A to {last} in order:
{listing}

Decide whether the user's product is the SAME product as one of the recalled ones: same design,
shape, pattern, logo and details. Same type of product is NOT enough (many dressers look alike).

Return ONLY a JSON object:
- "match": the letter of the matching recall, or null if none clearly matches
- "confidence": number from 0 to 1 that it is the same product
- "reason": one short sentence a parent can understand
"""


@lru_cache(maxsize=1)
def _index():
    import numpy as np

    if not INDEX.exists():
        return None
    data = np.load(INDEX, allow_pickle=False)
    emb = data["emb"].astype("float32")
    return {"emb": emb, "recall_id": data["recall_id"], "photo": data["photo"], "model": str(data["model"])}


@lru_cache(maxsize=1)
def _embedder():
    from fastembed import ImageEmbedding

    return ImageEmbedding(MODEL)


def embed(images) -> "list":
    """Unit-length embeddings for PIL images (or paths)."""
    import numpy as np

    vecs = np.array(list(_embedder().embed(list(images))), dtype="float32")
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9
    return vecs


def _pil(data: bytes):
    from PIL import Image, ImageOps

    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((768, 768))
    return img


def retrieve(photo: bytes, top: int = TOP_K * 2, exclude_photos: set[str] | None = None) -> list[tuple[int, float, str]]:
    """Recalls whose photos look most like this one: [(recall_id, similarity, photo_key)], best first.

    exclude_photos lets the evaluation hide the query's own photo from the index.
    """
    import numpy as np

    idx = _index()
    if idx is None or idx["model"] != MODEL:
        raise RuntimeError("photo index missing or built with a different model")
    q = embed([_pil(photo)])[0]
    sims = idx["emb"] @ q
    best: dict[int, tuple[float, str]] = {}
    for i in np.argsort(-sims):
        key = str(idx["photo"][i])
        if exclude_photos and key in exclude_photos:
            continue
        rid = int(idx["recall_id"][i])
        if rid not in best:
            best[rid] = (float(sims[i]), key)
            if len(best) >= top:
                break
    return [(rid, s, key) for rid, (s, key) in best.items()]


def describe(photo: bytes) -> dict:
    return llm.ask_json(DESCRIBE_PROMPT, images=[photo], max_tokens=1000)


def retrieve_by_words(photo: bytes, book: list[dict], top: int = TOP_K) -> list[tuple[int, float, str]]:
    """Fallback without the image model: the AI names the product, then the rulebook is searched."""
    d = describe(photo)
    queries = [" ".join(x for x in (d.get("brand"), d.get("product_type")) if x), d.get("product_type") or ""]
    queries += [" ".join((d.get("keywords") or [])[:2])]
    seen, out = set(), []
    for q in queries:
        for e in search.search(book, q, limit=top * 2):
            if e["recall_id"] not in seen:
                seen.add(e["recall_id"])
                out.append((e["recall_id"], 0.0, f"{e['recall_id']}_0"))
    return out[:top]


@lru_cache(maxsize=1)
def _photo_urls() -> dict:
    """recall_id -> list of CPSC photo URLs (only needed when a thumbnail isn't on disk)."""
    import json

    f = Path("data/recalls.json")
    if not f.exists():
        return {}
    return {r["recall_id"]: [i["url"] for i in r.get("images", [])] for r in json.loads(f.read_text())}


@lru_cache(maxsize=256)
def _download(url: str) -> bytes | None:
    import requests

    from .cpsc import HEADERS

    try:
        r = requests.get(url, headers={**HEADERS, "Accept": "image/*"}, timeout=10)
        if r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image"):
            img = _pil(r.content)
            img.thumbnail((320, 320))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=75)
            return buf.getvalue()
    except Exception:
        pass
    return None


def thumb(photo_key: str) -> bytes | None:
    """The recall photo for a key like "9975_1": from data/thumbs, or downloaded from CPSC if missing."""
    f = THUMBS / f"{photo_key}.jpg"
    if f.exists():
        return f.read_bytes()
    try:
        rid, i = photo_key.rsplit("_", 1)
        url = _photo_urls().get(int(rid), [])[int(i)]
    except (ValueError, IndexError):
        return None
    return _download(url)


def compare(photo: bytes, cands: list[tuple[dict, bytes]]) -> dict:
    """Ask the AI whether the user's product is the same as one of the candidate recalls."""
    letters = "ABCDEFGHIJ"
    listing = "\n".join(f"{letters[i]}: {e['title']}" for i, (e, _) in enumerate(cands))
    prompt = COMPARE_PROMPT.format(n_plus_1=len(cands) + 1, last=letters[len(cands) - 1], listing=listing)
    out = llm.ask_json(prompt, images=[photo] + [img for _, img in cands], max_tokens=1000)
    letter = (out.get("match") or "").strip().upper()[:1] if isinstance(out.get("match"), str) else None
    pos = letters.find(letter) if letter else -1
    try:
        conf = float(out.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    return {"index": pos if 0 <= pos < len(cands) else None, "confidence": conf, "reason": out.get("reason") or ""}


def verdict(photo: bytes, book: list[dict], exclude_photos: set[str] | None = None,
            min_confidence: float = MIN_CONFIDENCE) -> dict:
    """Same shape as match.verdict(), with kind="appearance" on the candidate."""
    by_id = {e["recall_id"]: e for e in book}
    try:
        if os.getenv("RECALLENS_DISABLE_IMAGE_MODEL") == "1":  # small hosts: skip the image model
            raise RuntimeError("image model disabled")
        found = retrieve(photo, exclude_photos=exclude_photos)
        method = "image model"
    except Exception:
        found = retrieve_by_words(photo, book)
        method = "description"
    cands = []
    for rid, sim, key in found:
        entry, img = by_id.get(rid), thumb(key)
        if entry and img:
            cands.append((entry, img, sim, key))
        if len(cands) >= TOP_K:
            break
    base = {"retake_photo": False, "method": method, "shortlist": [c[0]["recall_id"] for c in cands]}
    if not cands:
        return {**base, "verdict": match.NO_MATCH, "confidence": 0.0, "candidates": [],
                "reason": "No recalled product in the rulebook looks like this one."}
    res = compare(photo, [(c[0], c[1]) for c in cands])
    if res["index"] is None or res["confidence"] < min_confidence:
        return {**base, "verdict": match.NO_MATCH, "confidence": res["confidence"], "candidates": [],
                "reason": "None of the closest-looking recalls is the same product. "
                          "Appearance alone can't rule out a recall: check the label if there is one."}
    entry, key = cands[res["index"]][0], cands[res["index"]][3]
    cand = {"entry": entry, "version": (entry["rules"].get("affected") or [None])[0], "score": res["confidence"],
            "code_score": 0.0, "why": f"looks the same ({res['reason']})", "kind": "appearance", "photo_key": key}
    return {**base, "verdict": match.POSSIBLE, "confidence": res["confidence"], "candidates": [cand],
            "reason": "This looks like a recalled product. Compare it with the recall photo and the official notice: "
                      "only the details in the notice can confirm it."}


def check_photo(images: list[bytes], book: list[dict]) -> tuple[dict, dict]:
    """Photo of a product or a listing screenshot.

    Printed codes win when they match (an exact code is stronger evidence than looks). Otherwise the
    product is compared by appearance; a brand-and-type-only match is kept as a fallback.
    """
    from . import label

    reading = label.read(images[:3])
    by_codes = match.verdict(reading, book)
    top = (by_codes["candidates"] or [{}])[0]
    if by_codes["verdict"] != match.NO_MATCH and top.get("kind") == "code":
        return reading, {**by_codes, "method": "printed codes"}
    by_look = verdict(images[0], book)
    if by_look["verdict"] == match.NO_MATCH and by_codes["verdict"] != match.NO_MATCH:
        return reading, {**by_codes, "method": "brand and product type"}
    return reading, by_look
