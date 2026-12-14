"""Small in-memory rate limiter. It assumes a single server process."""
import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, rules, clock=time.monotonic):
        self.rules = rules  # [(requests, seconds), ...]
        self.window = max(seconds for _, seconds in rules)
        self.clock = clock
        self.hits = {}
        self.lock = threading.Lock()

    def retry_after(self, key):
        """Records a request. Returns 0 if allowed, else the seconds to wait."""
        now = self.clock()
        with self.lock:
            if len(self.hits) > 5000:  # forget idle visitors
                self.hits = {k: v for k, v in self.hits.items() if now - v[-1] < self.window}
            hits = self.hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            for limit, seconds in self.rules:
                recent = [t for t in hits if now - t < seconds]
                if len(recent) >= limit:
                    return max(1, int(seconds - (now - recent[-limit])) + 1)
            hits.append(now)
            return 0
