"""Spending guard and anonymous counters for the hosted app.

Each photo check costs about a cent in API fees, so the app caps checks per day (all users
together) and per visit. Counters hold numbers only: no photos, names or IP addresses.
"""

from __future__ import annotations

import datetime as dt
import json
import threading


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


def log_event(kind: str, **fields) -> None:
    """One JSON line in the host's logs (visible only to the app owner). Numbers and labels only."""
    safe = {k: v for k, v in fields.items() if isinstance(v, (int, float, bool)) or k in {"verdict", "answer", "tab"}}
    print("[recallens] " + json.dumps({"event": kind, "at": dt.datetime.utcnow().isoformat(timespec="seconds"), **safe}),
          flush=True)
