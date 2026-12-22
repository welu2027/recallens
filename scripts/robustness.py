"""Worn-label stress test: how much worse does Recallens get when the photo is bad?

Takes the 50 held-out label photos (data/test_split.json) and checks each one four ways: as is,
blurred, with a glare spot, and at low resolution. Damage is applied after the photo is resized
the way the app resizes it, and is seeded so every run damages photos the same way.

Writes research/robustness.md and data/robustness_results.json. About 200 AI calls.

Example:
    python scripts/robustness.py
"""

import argparse
import hashlib
import io
import json
import random
import sys
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import cpsc, label, llm, match  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--split", default="data/test_split.json")
p.add_argument("--limit", type=int, default=None)
args = p.parse_args()

book = json.loads(Path("data/rulebook.json").read_text())
tests = json.loads(Path(args.split).read_text())["positives"][: args.limit]
session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
CACHE = Path("data/photo_cache")


def download(url: str) -> bytes:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + Path(url.split("?")[0]).suffix[:5])
    if f.exists():
        return f.read_bytes()
    for attempt in range(3):
        r = session.get(url, timeout=30)
        if r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image"):
            f.write_bytes(r.content)
            return r.content
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"couldn't download {url}")


def base(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((llm.MAX_SIDE, llm.MAX_SIDE))
    return img


def blur(img, rng):
    return img.filter(ImageFilter.GaussianBlur(radius=max(2.0, 0.006 * max(img.size))))


def glare(img, rng):
    """A bright, soft spot over part of the photo, like a phone flash on a glossy label."""
    w, h = img.size
    r = int(0.22 * max(w, h))
    cx, cy = rng.randint(r // 2, max(r // 2, w - r // 2)), rng.randint(r // 2, max(r // 2, h - r // 2))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=235)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=r // 3))
    return Image.composite(Image.new("RGB", img.size, (255, 255, 255)), img, mask)


def low_res(img, rng):
    """A far-away or low-quality photo: a quarter of the resolution, scaled back up."""
    w, h = img.size
    return img.resize((max(1, w // 4), max(1, h // 4)), Image.BILINEAR).resize((w, h), Image.BICUBIC)


CONDITIONS = [("As photographed", None), ("Blurred", blur), ("Glare spot", glare), ("Low resolution", low_res)]

rows, summary = [], {}
for name, fn in CONDITIONS:
    stats = {"caught": 0, "wrong": 0, "retake": 0, "no_match": 0, "errors": 0, "n": 0}
    for t in tests:
        rng = random.Random(f"{t['recall_id']}-{name}")
        try:
            img = base(download(t["image"]))
            if fn:
                img = fn(img, rng)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=90)
            reading = label.read([buf.getvalue()])
            out = match.verdict(reading, book)
        except Exception as err:
            stats["errors"] += 1
            rows.append({"condition": name, "recall_id": t["recall_id"], "error": str(err)})
            print(f"  ERROR {name} {t['title'][:50]}: {err}")
            continue
        stats["n"] += 1
        top = out["candidates"][0]["entry"]["recall_id"] if out["candidates"] else None
        hit = out["verdict"] != match.NO_MATCH and top == t["recall_id"]
        wrong = out["verdict"] != match.NO_MATCH and top != t["recall_id"]
        stats["caught"] += hit
        stats["wrong"] += wrong
        if out["verdict"] == match.NO_MATCH:
            stats["no_match"] += 1
            stats["retake"] += bool(out.get("retake_photo"))
        rows.append({"condition": name, "recall_id": t["recall_id"], "verdict": out["verdict"], "hit": hit,
                     "wrong_recall": wrong, "retake_photo": out.get("retake_photo"),
                     "legibility": reading.get("legibility"), "read": reading})
        print(f"  {name:16s} {'CAUGHT' if hit else 'wrong ' if wrong else 'missed'} {t['title'][:55]}")
    summary[name] = stats
    print(f"{name}: caught {stats['caught']}/{stats['n']}")

Path("data/robustness_results.json").write_text(json.dumps({"summary": summary, "results": rows}, indent=1,
                                                           ensure_ascii=False))
md = ["# Worn-label stress test", "",
      f"The {len(tests)} held-out label photos, checked as photographed and with three kinds of damage: blur "
      "(Gaussian, radius about 0.6% of the photo's longest side), a soft glare spot covering roughly a sixth of "
      "the photo, and a quarter of the resolution. Damage is seeded, so reruns damage each photo the same way.", "",
      "| Photo | Caught (right recall) | Flagged a different recall | No match, asked to retake the photo | "
      "No match, no retake prompt | Errors |", "|---|---|---|---|---|---|"]
for name, _ in CONDITIONS:
    s = summary[name]
    n = max(s["n"], 1)
    md.append(f"| {name} | {s['caught']}/{s['n']} ({s['caught'] / n:.0%}) | {s['wrong']}/{s['n']} | "
              f"{s['retake']}/{s['n']} | {s['no_match'] - s['retake']}/{s['n']} | {s['errors']} |")
md += ["", "What to look for: when damage makes a label unreadable, the safe outcome is \"No match, asked to retake "
       "the photo\", not a different recall. This run uses the same AI model and rulebook as the app."]
Path("research/robustness.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
