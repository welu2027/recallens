"""Offline tests for v2: usage store, languages, no-label matching and the Telegram bot. No network, no API key."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recallens import appearance, i18n, match, usage  # noqa: E402

ENTRY = {"recall_id": 7, "title": "Acme Recalls Baby Loungers Due to Suffocation Risk", "date": "2026-05-01",
         "rules": {"brand": "Acme", "product_type": "baby lounger", "for_children": True, "checkability": "by_appearance",
                   "hazard": "Suffocation risk.", "what_to_do": "Stop using it.", "affected": [{"model": None}]}}
OTHER = {"recall_id": 8, "title": "Beta Recalls Dressers Due to Tip-Over Hazard", "date": "2026-04-01",
         "rules": {"brand": "Beta", "product_type": "dresser", "checkability": "by_appearance", "affected": []}}
BOOK = [ENTRY, OTHER]


# ---------- usage store ----------
def test_stats_merge_and_summary():
    total = usage.Stats.merge({"2026-12-06": {"check": 2}}, {"2026-12-06": {"check": 1, "visit": 3}, "2026-12-07": {"visit": 1}})
    assert total == {"2026-12-06": {"check": 3, "visit": 3}, "2026-12-07": {"visit": 1}}
    s = usage.summarize(total)
    assert s["visit"] == 4 and s["check"] == 3 and s["active_days"] == 2


def test_stats_flush_adds_to_gist(monkeypatch):
    store = {"content": json.dumps({"2026-12-06": {"check": 5}})}

    class R:
        def __init__(self, data=None):
            self.data, self.ok = data, True

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    import requests

    monkeypatch.setattr(requests, "get", lambda *a, **k: R({"files": {usage.STATS_FILE: {"content": store["content"]}}}))
    monkeypatch.setattr(requests, "patch", lambda *a, **k: (store.update(content=k["json"]["files"][usage.STATS_FILE]["content"]), R())[1])
    s = usage.Stats("gist", "token", flush_every_n=10**6, flush_every_s=10**6)
    s.add("check", day="2026-12-06")
    s.add("visit", day="2026-12-07")
    assert s.flush()
    assert json.loads(store["content"]) == {"2026-12-06": {"check": 6}, "2026-12-07": {"visit": 1}}


def test_stats_disabled_is_harmless():
    s = usage.Stats(None, None)
    s.add("check")
    assert not s.enabled and s.totals()["%s" % next(iter(s.totals()))]["check"] == 1


# ---------- languages ----------
def test_built_in_languages_are_complete_and_safe():
    for code, table in i18n.BUILT_IN.items():
        assert set(table) == set(i18n.EN), code
        for k, v in table.items():
            assert re.findall(r"{\w+}", v) == re.findall(r"{\w+}", i18n.EN[k]), (code, k)


def test_unknown_language_falls_back_to_english_without_api(monkeypatch):
    monkeypatch.setattr(i18n, "ai_translate_table", lambda name: (_ for _ in ()).throw(RuntimeError("no key")))
    i18n.strings.cache_clear()
    assert i18n.strings("pl")["check_btn"] == i18n.EN["check_btn"]
    assert i18n.strings("es")["check_btn"] == i18n.ES["check_btn"]


def test_translate_many_batches_and_caches(monkeypatch):
    calls = []

    def fake(prompt, **kw):
        items = json.loads(prompt.rsplit("\n\n", 1)[1])
        calls.append(items)
        return {"items": [f"ES:{x}" for x in items]}

    monkeypatch.setattr(i18n.llm, "ask_json", fake)
    assert i18n.translate_many(["Hazard A", "", "Hazard B"], "es") == ["ES:Hazard A", "", "ES:Hazard B"]
    assert i18n.translate_many(["Hazard A"], "es") == ["ES:Hazard A"]
    assert len(calls) == 1 and i18n.translate_many(["x"], "en") == ["x"]


# ---------- no-label matching ----------
def test_compare_parses_letter_and_confidence(monkeypatch):
    monkeypatch.setattr(appearance.llm, "ask_json", lambda *a, **k: {"match": "B", "confidence": "0.9", "reason": "same"})
    out = appearance.compare(b"me", [(OTHER, b"a"), (ENTRY, b"b")])
    assert out == {"index": 1, "confidence": 0.9, "reason": "same"}
    monkeypatch.setattr(appearance.llm, "ask_json", lambda *a, **k: {"match": None, "confidence": 0.2})
    assert appearance.compare(b"me", [(OTHER, b"a")])["index"] is None


def test_appearance_verdict_is_never_recalled(monkeypatch):
    monkeypatch.setattr(appearance, "retrieve", lambda photo, exclude_photos=None: [(8, 0.9, "8_0"), (7, 0.8, "7_0")])
    monkeypatch.setattr(appearance, "thumb", lambda key: b"jpg")
    monkeypatch.setattr(appearance, "compare", lambda photo, cands: {"index": 1, "confidence": 0.92, "reason": "same pattern"})
    out = appearance.verdict(b"photo", BOOK)
    assert out["verdict"] == match.POSSIBLE and out["candidates"][0]["entry"]["recall_id"] == 7
    assert out["candidates"][0]["photo_key"] == "7_0" and out["method"] == "image model"
    monkeypatch.setattr(appearance, "compare", lambda photo, cands: {"index": 1, "confidence": 0.4, "reason": "unsure"})
    assert appearance.verdict(b"photo", BOOK)["verdict"] == match.NO_MATCH


def test_appearance_falls_back_to_words_without_image_model(monkeypatch):
    monkeypatch.setattr(appearance, "retrieve", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no index")))
    monkeypatch.setattr(appearance, "describe", lambda photo: {"brand": "Acme", "product_type": "baby lounger", "keywords": []})
    monkeypatch.setattr(appearance, "thumb", lambda key: b"jpg")
    monkeypatch.setattr(appearance, "compare", lambda photo, cands: {"index": 0, "confidence": 0.8, "reason": "same"})
    out = appearance.verdict(b"photo", BOOK)
    assert out["method"] == "description" and out["candidates"][0]["entry"]["recall_id"] == 7


def test_check_photo_prefers_printed_codes(monkeypatch):
    from recallens import label

    book = [{"recall_id": 9, "title": "Zeta X100", "date": "2026-01-01",
             "rules": {"brand": "Zeta", "affected": [{"model": "X100", "upcs": [], "serial_rule": None, "date_rule": None}]}}]
    monkeypatch.setattr(label, "read", lambda imgs: {"brand": "Zeta", "model_numbers": ["X100"], "serial_numbers": [],
                                                     "date_codes": [], "upcs": [], "legibility": "clear"})
    monkeypatch.setattr(appearance, "verdict", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not needed")))
    _, res = appearance.check_photo([b"x"], book)
    assert res["verdict"] == match.RECALLED and res["method"] == "printed codes"


# ---------- Telegram bot ----------
def test_bot_language_and_message(monkeypatch):
    monkeypatch.setenv("RECALLENS_BOT_SERVER", "0")
    from bot import telegram_bot as tb

    assert tb.Bot.lang_of({"language_code": "es-MX"}) == "es"
    assert tb.Bot.lang_of({"language_code": "zh-hant"}) == "zh-Hant"
    assert tb.Bot.lang_of({}) == "en"
    b = tb.Bot.__new__(tb.Bot)
    b.recalls = {7: {"url": "https://www.cpsc.gov/x"}}
    res = {"verdict": match.POSSIBLE, "reason": "Looks the same.", "candidates": [{"entry": ENTRY}]}
    text = b.format_result(res, "en")
    assert "Possible match" in text and "Suffocation risk." in text and "https://www.cpsc.gov/x" in text


def test_thumb_falls_back_to_cpsc_url(monkeypatch, tmp_path):
    monkeypatch.setattr(appearance, "THUMBS", tmp_path)
    monkeypatch.setattr(appearance, "_photo_urls", lambda: {42: ["u0", "u1"]})
    monkeypatch.setattr(appearance, "_download", lambda url: b"img:" + url.encode())
    assert appearance.thumb("42_1") == b"img:u1"
    assert appearance.thumb("42_5") is None and appearance.thumb("bad") is None
    (tmp_path / "42_0.jpg").write_bytes(b"local")
    assert appearance.thumb("42_0") == b"local"
