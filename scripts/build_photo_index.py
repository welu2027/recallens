"""Build the photo index for no-label matching (runs on GitHub Actions; CPSC blocks most other hosts).

For each recall, downloads up to --per-recall CPSC photos, saves a small thumbnail
(data/thumbs/<recall_id>_<i>.jpg, used when the AI compares photos) and stores an embedding of
each photo in data/photo_index.npz. Reruns only add photos that aren't indexed yet.

Example:
    python scripts/build_photo_index.py --per-recall 2
"""

import argparse
import io
import sys
import time
from pathlib import Path

import numpy as np
import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import appearance, cpsc  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--recalls", default="data/recalls.json")
p.add_argument("--per-recall", type=int, default=2)
p.add_argument("--thumb", type=int, default=240, help="thumbnail longest side in pixels")
p.add_argument("--limit", type=int, default=None, help="only this many recalls (for a quick test)")
p.add_argument("--workers", type=int, default=6, help="parallel downloads")
args = p.parse_args()

session = requests.Session()
session.headers.update({**cpsc.HEADERS, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})


def fetch(url: str):
    for attempt in range(3):
        try:
            r = session.get(url, timeout=30)
            if r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image"):
                return Image.open(io.BytesIO(r.content)).convert("RGB")
        except (requests.RequestException, OSError):
            pass
        time.sleep(2 * (attempt + 1))
    return None


old = {"emb": np.zeros((0, 0), dtype="float16"), "recall_id": np.zeros(0, dtype="int64"), "photo": np.zeros(0, dtype="U32")}
if appearance.INDEX.exists():
    d = np.load(appearance.INDEX, allow_pickle=False)
    if str(d["model"]) == appearance.MODEL:
        old = {k: d[k] for k in ("emb", "recall_id", "photo")}
    else:
        print(f"Index was built with {d['model']}; rebuilding with {appearance.MODEL}")
have = set(old["photo"].tolist())

appearance.THUMBS.mkdir(parents=True, exist_ok=True)
recalls = cpsc.load(args.recalls)[: args.limit]
todo = [(r["recall_id"], i, img["url"]) for r in recalls for i, img in enumerate(r["images"][: args.per_recall])
        if f"{r['recall_id']}_{i}" not in have]
print(f"{len(have)} photos already indexed; {len(todo)} to add ({appearance.MODEL})")

new_emb, new_rid, new_key, failed = [], [], [], 0
batch, meta = [], []


def flush():
    if batch:
        new_emb.append(appearance.embed(batch).astype("float16"))
        new_rid.extend(m[0] for m in meta)
        new_key.extend(m[1] for m in meta)
        batch.clear()
        meta.clear()


def get(job):
    rid, i, url = job
    img = fetch(url)
    if img is None:
        return None
    key = f"{rid}_{i}"
    t = img.copy()
    t.thumbnail((args.thumb, args.thumb))
    t.save(appearance.THUMBS / f"{key}.jpg", "JPEG", quality=72, optimize=True)
    img.thumbnail((768, 768))
    return rid, key, img


from concurrent.futures import ThreadPoolExecutor  # noqa: E402

with ThreadPoolExecutor(max_workers=args.workers) as pool:  # downloads in parallel, embeddings in batches
    for n, got in enumerate(pool.map(get, todo), 1):
        if got is None:
            failed += 1
        else:
            rid, key, img = got
            batch.append(img)
            meta.append((rid, key))
            if len(batch) >= 32:
                flush()
        if n % 500 == 0:
            print(f"  {n}/{len(todo)} photos")
flush()

if new_emb:
    emb = np.concatenate([old["emb"]] + new_emb) if old["emb"].size else np.concatenate(new_emb)
    rid = np.concatenate([old["recall_id"], np.array(new_rid, dtype="int64")])
    key = np.concatenate([old["photo"], np.array(new_key, dtype="U32")])
    np.savez_compressed(appearance.INDEX, emb=emb, recall_id=rid, photo=key, model=np.array(appearance.MODEL))
    print(f"Index now has {len(key)} photos from {len(set(rid.tolist()))} recalls ({failed} downloads failed)")
else:
    print(f"Nothing new to index ({failed} downloads failed)")
