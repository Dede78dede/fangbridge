# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Rate Limiter — Sliding window, 0 deps, >100K req/s per IP."""

import collections
import json
import sys
import threading
import time

DEFAULT_MAX = 100
DEFAULT_WINDOW = 60


class RateLimiter:
    """Thread-safe sliding window rate limiter per IP."""

    def __init__(self, max_requests=DEFAULT_MAX, window_secs=DEFAULT_WINDOW):
        self.max = max_requests
        self.window = window_secs
        self._windows = {}  # ip → deque of timestamps
        self._blocked = collections.defaultdict(int)
        self._lock = threading.Lock()

    def allow(self, ip="127.0.0.1"):
        """Check if request is allowed. Returns (allowed: bool, remaining: int)."""
        now = time.time()
        with self._lock:
            if ip not in self._windows:
                self._windows[ip] = collections.deque()
            w = self._windows[ip]
            # Remove expired
            while w and w[0] < now - self.window:
                w.popleft()
            if len(w) >= self.max:
                self._blocked[ip] += 1
                return False, 0
            w.append(now)
            return True, self.max - len(w)

    def stats(self):
        """Return rate limiter statistics."""
        with self._lock:
            ips = len(self._windows)
            total_blocked = sum(self._blocked.values())
            return {
                "ips_tracked": ips,
                "blocked_total": total_blocked,
                "max_per_window": self.max,
                "window_secs": self.window,
            }


# Global singleton
_limiter = RateLimiter()


def check_rate(ip="127.0.0.1"):
    """Quick inline check. Raises no exception."""
    allowed, remaining = _limiter.allow(ip)
    return allowed


# Module-level helpers
def rate_check(ip="127.0.0.1"):
    """Quick check if request is allowed."""
    allowed, remaining = _limiter.allow(ip)
    return allowed


def rate_stats():
    """Return rate limiter statistics."""
    return _limiter.stats()


# MCP
def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "rate_check",
                        "description": "Check if IP is rate limited",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"ip": {"type": "string"}},
                        },
                    },
                    {
                        "name": "rate_stats",
                        "description": "Rate limiter statistics",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "rate_check":
            allowed, remaining = _limiter.allow(a.get("ip", "127.0.0.1"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"allowed": allowed, "remaining": remaining}
                            ),
                        }
                    ]
                },
            }
        elif t == "rate_stats":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(_limiter.stats(), indent=2)}
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
