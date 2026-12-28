"""FangBridge Distributed Memory Sync — Redis + file-based fallback.

Syncs memory, engram, and session data across multiple FangBridge instances.
Primary: Redis pub/sub (when available)
Fallback: File-based polling (zero dependencies)
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any, Callable

SYNC_DIR = os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync"))
SYNC_INTERVAL_SEC = float(os.environ.get("FB_SYNC_INTERVAL", "5.0"))


class MemorySync:
    """Distributed memory sync with Redis primary + file fallback."""

    def __init__(self, node_id: str | None = None) -> None:
        self.node_id = node_id or hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]
        self._lock = threading.Lock()
        self._listeners: dict[str, list[Callable[..., Any]]] = {}
        self._redis: Any = None  # Redis client or None
        self._running = False
        os.makedirs(SYNC_DIR, exist_ok=True)

    def _init_redis(self) -> None:
        """Try to connect to Redis, fall back to file sync."""
        try:
            import redis  # type: ignore
            self._redis = redis.Redis(host="localhost", port=6379, socket_timeout=0.1)
            self._redis.ping()
            print(f"[sync] Redis connected (node: {self.node_id})")
        except Exception:
            self._redis = None
            print(f"[sync] File-based sync (node: {self.node_id})")

    @property
    def mode(self) -> str:
        return "redis" if self._redis else "file"

    # ── Publish ──────────────────────────────────
    def publish(self, channel: str, data: dict[str, Any]) -> None:
        """Publish data to a channel. Received by all listeners."""
        message = json.dumps({
            "node": self.node_id,
            "channel": channel,
            "ts": time.time(),
            "data": data,
        })

        if self._redis:
            try:
                self._redis.publish(channel, message)
            except Exception:
                pass  # Redis failed, use file fallback

        # Always write to file (durable + fallback)
        self._write_file(channel, message)

    def _write_file(self, channel: str, message: str) -> None:
        """Write sync message to file."""
        fpath = os.path.join(SYNC_DIR, f"{channel}.jsonl")
        with self._lock:
            with open(fpath, "a") as f:
                f.write(message + "\n")

    # ── Subscribe ────────────────────────────────
    def subscribe(self, channel: str, callback: Callable[[dict[str, Any]], None]) -> None:
        """Subscribe to a channel. Callback receives decoded data dict."""
        if channel not in self._listeners:
            self._listeners[channel] = []
        self._listeners[channel].append(callback)

    def start(self) -> None:
        """Start background sync listener."""
        self._running = True
        if self._redis:
            t = threading.Thread(target=self._redis_listen, daemon=True)
            t.start()
        t2 = threading.Thread(target=self._file_poll, daemon=True)
        t2.start()

    def stop(self) -> None:
        self._running = False

    def _redis_listen(self) -> None:
        """Listen for Redis pub/sub messages."""
        try:
            pubsub = self._redis.pubsub()
            for channel in self._listeners:
                pubsub.subscribe(channel)
            while self._running:
                msg = pubsub.get_message(timeout=1.0)
                if msg and msg["type"] == "message":
                    self._dispatch(msg["channel"].decode(), json.loads(msg["data"]))
        except Exception:
            pass

    def _file_poll(self) -> None:
        """Poll file-based sync (fallback)."""
        last_positions: dict[str, int] = {}
        while self._running:
            for channel in self._listeners:
                fpath = os.path.join(SYNC_DIR, f"{channel}.jsonl")
                if not os.path.exists(fpath):
                    continue
                pos = last_positions.get(channel, 0)
                with open(fpath) as f:
                    f.seek(pos)
                    for line in f:
                        try:
                            data = json.loads(line)
                            if data.get("node") != self.node_id:  # Don't echo self
                                self._dispatch(channel, data)
                        except json.JSONDecodeError:
                            pass
                    last_positions[channel] = f.tell()
            time.sleep(SYNC_INTERVAL_SEC)

    def _dispatch(self, channel: str, data: dict[str, Any]) -> None:
        """Dispatch message to all listeners on a channel."""
        for cb in self._listeners.get(channel, []):
            try:
                cb(data.get("data", data))
            except Exception:
                pass

    # ── High-level API ──────────────────────────
    def sync_memory(self, content: str) -> None:
        """Sync a memory store operation across nodes."""
        self.publish("memory", {"action": "store", "content": content, "ts": time.time()})

    def sync_engram(self, title: str, content: str) -> None:
        """Sync an engram save operation."""
        self.publish("engram", {"action": "save", "title": title, "content": content, "ts": time.time()})

    def status(self) -> dict[str, Any]:
        return {"mode": self.mode, "node_id": self.node_id, "channels": list(self._listeners.keys())}


# Singleton
_sync: MemorySync | None = None


def get_sync() -> MemorySync:
    global _sync
    if _sync is None:
        _sync = MemorySync()
    return _sync
