"""Spending guard and anonymous usage counts for the hosted app and the Telegram bot.

Each photo check costs about a cent in API fees, so checks are capped per day (all users
together) and per visit. Counts are numbers only: no photos, names, chat IDs or IP addresses.

Counts are kept in memory and, if configured, saved to a private GitHub gist so they survive
restarts (the app restarts after every daily data update). Configure with two secrets:
    STATS_GIST_ID   id of a private gist (create one with any file in it)
    STATS_TOKEN     a GitHub token that can edit gists (classic token with the "gist" scope)
Without them, counts only go to the host's logs.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time

STATS_FILE = "recallens_stats.json"


class Limiter:
    def __init__(self, daily_cap: int):
        self.daily_cap = daily_cap
        self._day = None
        self._count = 0
        self._lock = threading.Lock()

    def allow(self, today: dt.date | None = None) -> bool:
        """Count one check if today's cap isn't reached yet."""
        today = today or dt.date.today()
        with self._lock:
            if today != self._day:
                self._day, self._count = today, 0
            if self._count >= self.daily_cap:
                return False
            self._count += 1
            return True

    @property
    def used_today(self) -> int:
        return self._count if self._day == dt.date.today() else 0


class Stats:
    """Daily counters ({date: {event: n}}), flushed to a gist every few minutes or events."""

    def __init__(self, gist_id: str | None = None, token: str | None = None,
                 flush_every_s: float = 180, flush_every_n: int = 15):
        self.gist_id, self.token = gist_id, token
        self.flush_every_s, self.flush_every_n = flush_every_s, flush_every_n
        self._pending: dict[str, dict[str, int]] = {}
        self._n = 0
        self._last = time.time()
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return bool(self.gist_id and self.token)

    def add(self, event: str, n: int = 1, day: str | None = None) -> None:
        day = day or dt.date.today().isoformat()
        with self._lock:
            bucket = self._pending.setdefault(day, {})
            bucket[event] = bucket.get(event, 0) + n
            self._n += 1
            due = self._n >= self.flush_every_n or time.time() - self._last >= self.flush_every_s
        if due and self.enabled:
            threading.Thread(target=self.flush, daemon=True).start()

    @staticmethod
    def merge(total: dict, delta: dict) -> dict:
        for day, events in delta.items():
            bucket = total.setdefault(day, {})
            for k, v in events.items():
                bucket[k] = bucket.get(k, 0) + v
        return total

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}

    def load(self) -> dict:
        if not self.enabled:
            return {}
        import requests

        r = requests.get(f"https://api.github.com/gists/{self.gist_id}", headers=self._headers(), timeout=10)
        r.raise_for_status()
        f = r.json().get("files", {}).get(STATS_FILE)
        try:
            return json.loads(f["content"]) if f and f.get("content") else {}
        except ValueError:
            return {}

    def flush(self) -> bool:
        """Add pending counts to the gist. On failure, keep them for the next try."""
        with self._lock:
            delta, self._pending, self._n, self._last = self._pending, {}, 0, time.time()
        if not delta or not self.enabled:
            with self._lock:
                self.merge(self._pending, delta)
            return False
        try:
            import requests

            total = self.merge(self.load(), delta)
            r = requests.patch(f"https://api.github.com/gists/{self.gist_id}", headers=self._headers(), timeout=10,
                               json={"files": {STATS_FILE: {"content": json.dumps(total, indent=1, sort_keys=True)}}})
            r.raise_for_status()
            return True
        except Exception as err:
            print(f"[recallens] stats flush failed: {err}", flush=True)
            with self._lock:
                self.merge(self._pending, delta)
            return False

    def totals(self) -> dict:
        """Saved counts plus anything not yet saved."""
        try:
            saved = self.load()
        except Exception:
            saved = {}
        with self._lock:
            return self.merge(saved, json.loads(json.dumps(self._pending)))


_stats: Stats | None = None


def stats() -> Stats:
    global _stats
    if _stats is None:
        _stats = Stats(os.getenv("STATS_GIST_ID"), os.getenv("STATS_TOKEN"))
    return _stats


def log_event(kind: str, **fields) -> None:
    """Count the event and write one JSON line to the host's logs. Numbers and labels only."""
    safe = {k: v for k, v in fields.items()
            if isinstance(v, (int, float, bool)) or k in {"verdict", "answer", "tab", "lang", "mode", "source"}}
    print("[recallens] " + json.dumps({"event": kind, "at": dt.datetime.utcnow().isoformat(timespec="seconds"), **safe}),
          flush=True)
    s = stats()
    s.add(kind)
    if "verdict" in safe:
        s.add(f"{kind}:{safe['verdict']}")
    if "answer" in safe:
        s.add(f"{kind}:{safe['answer']}")
    if kind == "visit" and safe.get("returning"):
        s.add("visit:returning")
    if "source" in safe:
        s.add(f"{kind}:{safe['source']}")


def summarize(totals: dict) -> dict:
    """All-time totals per event, plus active days."""
    out: dict[str, int] = {}
    for events in totals.values():
        for k, v in events.items():
            out[k] = out.get(k, 0) + v
    out["active_days"] = len(totals)
    return out
