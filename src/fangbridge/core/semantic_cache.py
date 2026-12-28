"""FangBridge Semantic Cache — embedding-based LLM response cache.

Sits before the LLM Gateway. When a query is semantically similar
(cosine > threshold) to a cached query, returns the cached response
instead of calling the LLM API.

Uses local ONNX embeddings (0 API cost) for similarity matching.
Backed by SQLite for persistence across restarts.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any, Optional

CACHE_DB = os.path.expanduser("~/.deepseek/data/semantic_cache.db")
SIMILARITY_THRESHOLD = float(os.environ.get("FB_CACHE_THRESHOLD", "0.92"))
MAX_CACHE_SIZE = int(os.environ.get("FB_CACHE_MAX", "1000"))
CACHE_TTL_HOURS = float(os.environ.get("FB_CACHE_TTL", "24.0"))


class SemanticCache:
    """Embedding-based semantic cache for LLM responses."""

    def __init__(self, threshold: float = SIMILARITY_THRESHOLD) -> None:
        self.threshold = threshold
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        import sqlite3
        os.makedirs(os.path.dirname(CACHE_DB), exist_ok=True)
        self.conn = sqlite3.connect(CACHE_DB, check_same_thread=False)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                response TEXT NOT NULL,
                embedding BLOB,
                hits INTEGER DEFAULT 1,
                created_at REAL,
                last_access REAL
            )
        """)
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_cache_last_access 
            ON cache(last_access)
        """)
        self.conn.commit()

    def _embed(self, text: str) -> list[float]:
        """Generate embedding for text using local ONNX model."""
        from fangbridge.utils.embedding import _onnx_session, embed
        if _onnx_session is None:
            from fangbridge.utils.embedding import _ensure_onnx
            _ensure_onnx()
        return embed(text)

    def _cosine(self, a: list[float], b: list[float]) -> float:
        """Cosine similarity between two vectors."""
        from fangbridge.utils.embedding import cosine_sim
        return cosine_sim(a, b)

    def get(self, query: str) -> Optional[str]:
        """Check cache for semantically similar query.
        
        Returns cached response if similarity > threshold, else None.
        """
        # Exact-match fast path: non richiede ONNX
        with self._lock:
            row = self.conn.execute(
                "SELECT response FROM cache WHERE query = ? ORDER BY last_access DESC LIMIT 1",
                (query,),
            ).fetchone()
        if row:
            return row[0]
        from fangbridge.utils.embedding import _onnx_session
        if _onnx_session is None:
            return None  # ONNX not available, solo exact-match
        self._evict_if_needed()

        try:
            query_embedding = self._embed(query)
        except Exception:
            return None  # Embedding failed, skip cache

        with self._lock:
            rows = self.conn.execute(
                "SELECT id, response, embedding FROM cache ORDER BY last_access DESC LIMIT 200"
            ).fetchall()

        best_score = 0.0
        best_response = None

        for row in rows:
            try:
                cached_embedding = json.loads(row[2]) if isinstance(row[2], str) else []
            except (json.JSONDecodeError, TypeError):
                continue

            if not cached_embedding:
                continue

            score = self._cosine(query_embedding, cached_embedding)
            if score > best_score:
                best_score = score
                best_response = row[1]

        if best_score >= self.threshold and best_response:
            # Update hit count
            with self._lock:
                self.conn.execute(
                    "UPDATE cache SET hits = hits + 1, last_access = ? WHERE response = ?",
                    (time.time(), best_response)
                )
                self.conn.commit()
            return best_response

        return None

    def set(self, query: str, response: str) -> None:
        """Store query-response pair in cache."""
        try:
            embedding = self._embed(query)
        except Exception:
            embedding = []  # exact-match resta disponibile senza ONNX

        mid = hashlib.sha256(query.encode()).hexdigest()[:16]
        embedding_json = json.dumps(embedding)

        with self._lock:
            self.conn.execute(
                """INSERT OR REPLACE INTO cache (id, query, response, embedding, hits, created_at, last_access)
                   VALUES (?, ?, ?, ?, 1, ?, ?)""",
                (mid, query, response, embedding_json, time.time(), time.time())
            )
            self.conn.commit()

    def _evict_if_needed(self) -> None:
        """Remove oldest entries if cache exceeds max size."""
        with self._lock:
            count = self.conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
            if count > MAX_CACHE_SIZE:
                # Delete oldest entries
                self.conn.execute(
                    "DELETE FROM cache WHERE id IN (SELECT id FROM cache ORDER BY last_access ASC LIMIT ?)",
                    (count - MAX_CACHE_SIZE + 100,)
                )
                self.conn.commit()

        # Also remove expired entries
        cutoff = time.time() - CACHE_TTL_HOURS * 3600
        with self._lock:
            self.conn.execute("DELETE FROM cache WHERE last_access < ?", (cutoff,))
            self.conn.commit()

    def stats(self) -> dict[str, Any]:
        """Return cache statistics."""
        with self._lock:
            total = self.conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
            total_hits = self.conn.execute("SELECT COALESCE(SUM(hits), 0) FROM cache").fetchone()[0]
        return {
            "entries": total,
            "total_hits": total_hits,
            "threshold": self.threshold,
            "max_size": MAX_CACHE_SIZE,
            "ttl_hours": CACHE_TTL_HOURS,
        }

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self.conn.execute("DELETE FROM cache")
            self.conn.commit()


# Singleton
_cache: Optional[SemanticCache] = None


def get_cache() -> SemanticCache:
    """Get or create the global semantic cache instance."""
    global _cache
    if _cache is None:
        _cache = SemanticCache()
    return _cache
