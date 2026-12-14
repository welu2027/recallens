"""Download photos of ordinary (not recalled) products and labels from Wikimedia Commons, for false-alarm tests.

Products are taken from categories that match the kinds of things that get recalled (high chairs,
dressers, power banks...), so the test is hard: a lazy matcher would flag them. Each file's license
and author are saved in data/negatives/manifest.json. These photos aren't guaranteed to be
non-recalled: if one is flagged, open it and check before counting it as a false alarm.

Runs on GitHub Actions (this repo's own computer can't reach Wikimedia).

Example:
    python scripts/fetch_negatives.py --per-category 5
"""

import argparse
import io
import json
import re
import time
from pathlib import Path

import requests
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "RecallensResearch/0.2 (https://github.com/welu2027/recallens; student research project)"}
OUT = Path("data/negatives")

PRODUCT_CATEGORIES = [
    "High chairs", "Baby walkers", "Baby strollers", "Cribs", "Chests of drawers", "Bunk beds", "Bassinets",
    "Playpens", "Baby gates", "Power banks", "Hair dryers", "Bicycle helmets", "Space heaters", "Electric kettles",
    "Toasters", "Pressure washers", "Stuffed toys", "Teething rings", "Children's bicycles", "Kick scooters",
    "Lawn mowers", "Ceiling fans", "Table lamps", "Coffee makers", "Electric fans",
]
LABEL_CATEGORIES = ["Nameplates", "Rating plates", "Product labels", "Type plates"]

p = argparse.ArgumentParser()
p.add_argument("--per-category", type=int, default=5)
p.add_argument("--max-labels", type=int, default=40)
args = p.parse_args()


def members(category: str, limit: int) -> list[dict]:
    params = {"action": "query", "generator": "categorymembers", "gcmtitle": f"Category:{category}",
              "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo", "iiprop": "url|extmetadata|mime",
              "iiurlwidth": 768, "format": "json"}
    try:
        r = requests.get(API, params=params, headers=HEADERS, timeout=30)
        pages = (r.json().get("query") or {}).get("pages") or {}
    except (requests.RequestException, ValueError):
        return []
    out = []
    for page in sorted(pages.values(), key=lambda x: x.get("title", "")):
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png") or not info.get("thumburl"):
            continue
        meta = info.get("extmetadata") or {}
        out.append({"title": page["title"], "url": info["thumburl"], "page": info.get("descriptionurl"),
                    "license": (meta.get("LicenseShortName") or {}).get("value", ""),
                    "author": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))[:120]})
        if len(out) >= limit:
            break
    return out


def save(item: dict, folder: Path, name: str) -> bool:
    try:
        r = requests.get(item["url"], headers=HEADERS, timeout=30)
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
    except (requests.RequestException, OSError):
        return False
    img.thumbnail((768, 768))
    folder.mkdir(parents=True, exist_ok=True)
    img.save(folder / f"{name}.jpg", "JPEG", quality=85)
    return True


manifest = []
for kind, cats, per in (("products", PRODUCT_CATEGORIES, args.per_category), ("labels", LABEL_CATEGORIES, args.max_labels)):
    for cat in cats:
        got = 0
        for item in members(cat, per * 2):
            name = re.sub(r"[^a-z0-9]+", "-", f"{cat}-{item['title'][5:]}".lower())[:80].strip("-")
            if save(item, OUT / kind, name):
                manifest.append({"kind": kind, "category": cat, "file": f"{kind}/{name}.jpg", **item})
                got += 1
            if got >= per:
                break
            time.sleep(0.2)
        print(f"  {kind:8s} {cat}: {got}")
        if kind == "labels" and sum(m["kind"] == "labels" for m in manifest) >= args.max_labels:
            break

(OUT / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
print(f"Saved {sum(m['kind'] == 'products' for m in manifest)} product photos and "
      f"{sum(m['kind'] == 'labels' for m in manifest)} label photos to {OUT}")
