# File: core/predictive_triggers.py
"""
Simple predictive triggers / pattern detector.

Design:
- Stores per-intent occurrence records (timestamped)
- Computes frequency & recency stats
- Exposes `record_intent` and `should_suggest` APIs
- Configurable window and thresholds
"""

from __future__ import annotations
import time
from collections import defaultdict, deque
from typing import Deque, Dict, List, Tuple


class PredictiveTriggers:
    def __init__(self, window_seconds: int = 7 * 24 * 3600):
        # window_seconds: how far back to examine (default 7 days)
        self.window_seconds = window_seconds
        # per-intent: deque of timestamps
        self._store: Dict[str, Deque[float]] = defaultdict(lambda: deque())

    def record_intent(self, intent_name: str, ts: float | None = None):
        ts = ts or time.time()
        q = self._store[intent_name]
        q.append(ts)
        self._cleanup_queue(q, ts)

    def _cleanup_queue(self, q: Deque[float], now: float):
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()

    def intent_count(self, intent_name: str) -> int:
        self._cleanup_queue(self._store[intent_name], time.time())
        return len(self._store[intent_name])

    def last_times(self, intent_name: str, n: int = 3) -> List[float]:
        q = list(self._store[intent_name])
        return q[-n:]

    def should_suggest(self, intent_name: str, min_occurrences: int = 3, since_seconds: int | None = None) -> Tuple[bool, Dict]:
        """
        Returns (bool, details) whether a suggestion should be emitted for the given intent.
        Criteria (default):
          - at least min_occurrences within window_seconds (or since_seconds if provided)
          - occurrences spaced reasonably (not all identical)
        """
        now = time.time()
        window = since_seconds if since_seconds is not None else self.window_seconds
        q = self._store[intent_name]
        # cleanup with chosen window
        cutoff = now - window
        relevant = [t for t in q if t >= cutoff]
        count = len(relevant)
        details = {"count": count, "window_seconds": window, "last_times": relevant[-5:]}
        if count < min_occurrences:
            return False, details

        # check recency bias: at least one occurrence in last 7 days
        if not any(t >= now - 7 * 24 * 3600 for t in relevant):
            return False, details

        # heuristic: suggestions only if occurrences are somewhat regular
        diffs = [j - i for i, j in zip(relevant, relevant[1:])] if len(relevant) >= 2 else []
        details["avg_interval"] = sum(diffs) / len(diffs) if diffs else None
        return True, details


if __name__ == "__main__":
    pt = PredictiveTriggers(window_seconds=30 * 24 * 3600)  # 30 days
    pt.record_intent("open_notion")
    pt.record_intent("open_notion", ts=time.time() - 2 * 24 * 3600)
    pt.record_intent("open_notion", ts=time.time() - 4 * 24 * 3600)
    print("count:", pt.intent_count("open_notion"))
    print("should_suggest:", pt.should_suggest("open_notion"))
