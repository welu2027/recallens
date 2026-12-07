"""Export the Recall Rulebook as an open dataset (dataset/): CSV + JSON Lines + Kaggle metadata.

Example:
    python scripts/export_dataset.py
Then upload: kaggle datasets create -p dataset   (or: kaggle datasets version -p dataset -m "update")
"""

import csv
import json
from pathlib import Path

book = json.loads(Path("data/rulebook.json").read_text())
recalls = {r["recall_id"]: r for r in json.loads(Path("data/recalls.json").read_text())}
out = Path("dataset")
out.mkdir(exist_ok=True)

cols = ["recall_id", "recall_number", "date", "title", "notice_url", "brand", "product_type", "for_children",
        "checkability", "checkability_reason", "identifiers_on_product", "label_location", "model_numbers",
        "upcs", "partial_recall", "hazard", "what_to_do", "units", "photo_count"]
with (out / "recall_rulebook.csv").open("w", newline="", encoding="utf-8") as f, \
        (out / "recall_rulebook.jsonl").open("w", encoding="utf-8") as fj:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for e in sorted(book, key=lambda e: e.get("date") or ""):
        ru, r = e["rules"], recalls.get(e["recall_id"], {})
        aff = ru.get("affected") or []
        w.writerow({
            "recall_id": e["recall_id"], "recall_number": r.get("recall_number"), "date": e.get("date"),
            "title": e.get("title"), "notice_url": r.get("url"), "brand": ru.get("brand"),
            "product_type": ru.get("product_type"), "for_children": ru.get("for_children"),
            "checkability": ru.get("checkability"), "checkability_reason": ru.get("checkability_reason"),
            "identifiers_on_product": "; ".join(ru.get("identifiers_on_product") or []),
            "label_location": ru.get("label_location"),
            "model_numbers": "; ".join(v.get("model") for v in aff if v.get("model")),
            "upcs": "; ".join(u for v in aff for u in (v.get("upcs") or [])),
            "partial_recall": any(v.get("serial_rule") or v.get("date_rule") for v in aff),
            "hazard": ru.get("hazard"), "what_to_do": ru.get("what_to_do"),
            "units": "; ".join(str(p.get("units")) for p in r.get("products", []) if p.get("units")),
            "photo_count": len(r.get("images", [])),
        })
        fj.write(json.dumps({"recall_id": e["recall_id"], "date": e.get("date"), "title": e.get("title"),
                             "notice_url": r.get("url"), "rules": ru}, ensure_ascii=False) + "\n")

(out / "dataset-metadata.json").write_text(json.dumps({
    "title": "Recall Rulebook: machine-checkable rules for CPSC recalls",
    "id": "wenhaolu49/recall-rulebook",
    "subtitle": "Which units each U.S. consumer-product recall covers, and how a person can tell",
    "licenses": [{"name": "CC-BY-4.0"}],
    "keywords": ["product safety", "recalls", "consumer protection", "children"],
}, indent=1))
print(f"Exported {len(book)} recalls to {out}/")
