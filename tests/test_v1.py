"""Offline tests for search, saved items and the spending guard. No network, no API key."""

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recallens import match, search, usage, watchlist  # noqa: E402

BOOK = [
    {"recall_id": 1, "title": "Anker Recalls Power Banks Due to Fire Hazard", "date": "2026-11-20",
     "rules": {"brand": "Anker", "product_type": "power bank", "for_children": False, "checkability": "label",
               "affected": [{"model": "A1263", "upcs": [], "serial_rule": None, "date_rule": None}]}},
    {"recall_id": 2, "title": "Fisher-Price Recalls Infant Sleepers", "date": "2026-06-01",
     "rules": {"brand": "Fisher-Price", "product_type": "infant sleeper", "for_children": True, "checkability": "label",
               "affected": [{"model": "RNP-77", "upcs": [], "serial_rule": None, "date_rule": None}]}},
]


def test_search_by_words_and_model():
    assert [e["recall_id"] for e in search.search(BOOK, "power bank")] == [1]
    assert [e["recall_id"] for e in search.search(BOOK, "rnp77")] == [2]      # dashes don't matter
    assert search.search(BOOK, "sleeper", kids_only=True)[0]["recall_id"] == 2
    assert search.search(BOOK, "power bank", kids_only=True) == []
    assert search.search(BOOK, "") == []


def test_recent():
    rows = search.recent(BOOK, days=30, today=dt.date(2026, 12, 6))
    assert [e["recall_id"] for e in rows] == [1]


def test_watchlist_roundtrip_and_recheck():
    reading = {"brand": "Anker", "product_type": "power bank", "model_numbers": ["A1263"], "upcs": []}
    item = watchlist.item_from_reading(reading, match.NO_MATCH, today=dt.date(2026, 12, 1))
    items = watchlist.decode(watchlist.encode([item]))
    assert items == [item] and "A1263" in watchlist.label(item)
    assert watchlist.recheck(item, BOOK)["verdict"] == match.RECALLED   # a recall that came out after saving
    assert watchlist.add(items, dict(item, s="2026-12-05"))[0]["s"] == "2026-12-05"   # same product replaced
    assert watchlist.decode("not-base64!!") == [] and watchlist.decode(None) == []


def test_watchlist_caps_length():
    items = [watchlist.item_from_reading({"brand": f"B{i}", "model_numbers": [f"M{i}"]}, match.NO_MATCH) for i in range(20)]
    assert len(watchlist.decode(watchlist.encode(items))) == watchlist.MAX_ITEMS


def test_daily_cap_resets_each_day():
    lim = usage.Limiter(2)
    d1, d2 = dt.date(2026, 12, 6), dt.date(2026, 12, 7)
    assert lim.allow(d1) and lim.allow(d1) and not lim.allow(d1)
    assert lim.allow(d2)


def test_junk_cpsc_record_is_dropped():
    from recallens import cpsc
    assert cpsc.is_junk("Error retrieving Recalls: The underlying provider failed on Open.")
    assert not cpsc.is_junk("Anker Recalls Power Banks Due to Fire Hazard")


def test_ask_json_retries_bad_json(monkeypatch):
    from recallens import llm

    class Block:
        type = "text"

        def __init__(self, text):
            self.text = text

    replies = iter(['{"a": "say "hi""}', '{"a": "say hi"}'])

    class Msgs:
        def create(self, **kw):
            return type("M", (), {"content": [Block(next(replies))]})()

    monkeypatch.setattr(llm, "client", lambda: type("C", (), {"messages": Msgs()})())
    assert llm.ask_json("x") == {"a": "say hi"}


def test_ask_json_retries_cut_off_reply_with_more_room(monkeypatch):
    from recallens import llm

    class Block:
        type = "text"

        def __init__(self, text):
            self.text = text

    budgets = []
    replies = iter([("", "max_tokens"), ('{"match": "A", "confid', "max_tokens"), ('{"match": "A", "confidence": 0.9}', "end_turn")])

    class Msgs:
        def create(self, **kw):
            budgets.append(kw["max_tokens"])
            text, stop = next(replies)
            return type("M", (), {"content": [Block(text)], "stop_reason": stop})()

    monkeypatch.setattr(llm, "client", lambda: type("C", (), {"messages": Msgs()})())
    assert llm.ask_json("x", max_tokens=300) == {"match": "A", "confidence": 0.9}
    assert budgets == [300, 600, 1200]
