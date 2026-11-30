"""Offline tests: no network, no API key. Run with:  python -m pytest -q"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recallens import cpsc, label, llm, match, rules  # noqa: E402

RAW = {
    "RecallID": 1,
    "RecallNumber": "25-001",
    "RecallDate": "2025-06-12T00:00:00",
    "Title": "Anker Recalls Power Banks Due to Fire Hazard",
    "URL": "https://www.cpsc.gov/Recalls/example",
    "Description": "Model A1263 power banks with qualifying serial numbers.",
    "Products": [{"Name": "PowerCore 10000", "Description": "Black power bank", "Model": "", "NumberOfUnits": "1,158,000"}],
    "ProductUPCs": [{"UPC": "848061073980"}],
    "Hazards": [{"Name": "Fire hazard"}],
    "Remedies": [{"Name": "Refund"}],
    "Images": [{"URL": "https://example.com/a.jpg", "Caption": "Location of model number label"}],
}


def entry(model, serial_rule=None, brand="Anker", upcs=()):
    return {"recall_id": model, "title": f"{brand} {model}", "date": "2025-01-01",
            "rules": {"brand": brand, "checkability": "label",
                      "affected": [{"model": model, "upcs": list(upcs), "serial_rule": serial_rule, "date_rule": None}]}}


BOOK = [entry("A1263", serial_rule="Only serial numbers listed on anker.com"),
        entry("RNP-77", brand="Fisher-Price"),
        entry("XJ-5000", brand="Acme", upcs=["012345678905"])]


def reading(models=(), upcs=(), brand=None, legibility="clear"):
    return {"brand": brand, "model_numbers": list(models), "serial_numbers": [], "date_codes": [],
            "upcs": list(upcs), "legibility": legibility}


def test_simplify_and_notice():
    r = cpsc.simplify(RAW)
    assert r["recall_id"] == 1 and r["date"] == "2025-06-12" and r["upcs"] == ["848061073980"]
    assert r["images"][0]["caption"].startswith("Location")
    text = cpsc.notice_text(r)
    assert "A1263" in text and "Model field: (empty)" in text


def test_exact_match_full_recall():
    out = match.verdict(reading(["RNP-77"], brand="Fisher-Price"), BOOK)
    assert out["verdict"] == match.RECALLED


def test_partial_recall_is_only_possible():
    out = match.verdict(reading(["A1263"], brand="Anker"), BOOK)
    assert out["verdict"] == match.POSSIBLE and "only covers some units" in out["reason"]


def test_lookalike_characters():
    s, _ = match.code_score("RNP-7?", "RNP-77")
    assert s == 0.8
    s, _ = match.code_score("XJ-5OOO", "XJ-5000")  # letter O read instead of zero
    assert s == 0.9
    assert match.verdict(reading(["XJ-5OOO"], brand="Acme"), BOOK)["verdict"] == match.POSSIBLE


def test_upc_match():
    assert match.verdict(reading(upcs=["012345678905"]), BOOK)["verdict"] == match.RECALLED


def test_brand_conflict_downgrades():
    assert match.verdict(reading(["RNP-77"], brand="Graco"), BOOK)["verdict"] == match.POSSIBLE


def test_no_match_and_unreadable():
    out = match.verdict(reading(["ZZ-1234"], brand="Other"), BOOK)
    assert out["verdict"] == match.NO_MATCH and not out["retake_photo"]
    out = match.verdict(reading([], legibility="unreadable"), BOOK)
    assert out["verdict"] == match.NO_MATCH and out["retake_photo"]


MATTRESS = {"recall_id": 99, "title": "Xinan Home Recalls WinxMatrs Mattresses Due to Risk of Injury", "date": "2026-01-01",
            "rules": {"brand": "WinxMatrs", "product_type": "mattress", "checkability": "by_appearance",
                      "affected": [{"model": None, "upcs": [], "serial_rule": None, "date_rule": None}]}}


def test_brand_and_type_fallback_is_only_possible():
    r = {**reading([], brand="WinxMatrs"), "product_type": "Mattress"}
    out = match.verdict(r, BOOK + [MATTRESS])
    assert out["verdict"] == match.POSSIBLE and out["candidates"][0]["entry"]["recall_id"] == 99
    assert "no model number" in out["reason"]


def test_brand_fallback_needs_same_product_type():
    r = {**reading(["A2147"], brand="WinxMatrs"), "product_type": "phone charger"}
    assert match.verdict(r, [MATTRESS])["verdict"] == match.NO_MATCH


def test_name_in_title_matches():
    r = {**reading(["EMERS", "EMERS-12\""], brand=None), "product_type": None}
    emer = {**MATTRESS, "recall_id": 98, "title": "Style Homeware Recalls Emerspring Mattresses", "rules": {**MATTRESS["rules"], "brand": None}}
    out = match.verdict(r, [emer])
    assert out["verdict"] == match.POSSIBLE


def test_short_codes_ignored():
    assert match.code_score("12", "12")[0] == 0.0


def test_rulebook_build_and_summary(tmp_path, monkeypatch):
    fake = {"brand": "Anker", "product_type": "power bank", "for_children": False,
            "affected": [{"model": "A1263", "upcs": [], "serial_rule": "some", "date_rule": None}],
            "identifiers_on_product": ["model number", "serial number"], "label_location": "bottom",
            "checkability": "label_plus_website", "checkability_reason": "x", "hazard": "fire", "what_to_do": "stop"}
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: json.loads(json.dumps(fake)))
    out = tmp_path / "rulebook.json"
    book = rules.build([cpsc.simplify(RAW)], out)
    assert len(book) == 1 and json.loads(out.read_text())[0]["rules"]["brand"] == "Anker"
    s = rules.summarize(book)
    assert s["counts"]["label_plus_website"] == 1 and s["checkable_from_product"] == 0.0
    # reruns reuse cached entries instead of calling the API again
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    assert len(rules.build([cpsc.simplify(RAW)], out)) == 1


def test_label_read_normalizes(monkeypatch):
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: {"brand": "Anker", "model_numbers": ["A1263", None]})
    r = label.read([b"fake"])
    assert r["model_numbers"] == ["A1263"] and r["upcs"] == [] and r["legibility"] == "partial"


def test_parse_json_variants():
    assert llm.parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('{"a": {"b": 2}} trailing') == {"a": {"b": 2}}


def test_image_block_resizes_and_strips(tmp_path):
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (4000, 3000), "white").save(buf, format="PNG")
    block = llm.image_block(buf.getvalue())
    assert block["source"]["media_type"] == "image/jpeg"
    import base64
    img = Image.open(io.BytesIO(base64.b64decode(block["source"]["data"])))
    assert max(img.size) <= llm.MAX_SIDE
