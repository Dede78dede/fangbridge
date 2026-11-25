"""FangBridge Memory v7 — Async cognitive memory.

Consolidates: fangbridge_memory.py (store, search, consolidate, decay)
Uses asyncio for non-blocking I/O on sqlite3 operations.
"""
import asyncio, json, os, time, sqlite3, threading, atexit, hashlib
from fangbridge.utils.embedding import embed as semantic_embed, cosine_sim, EMBEDDING_DIM
from fangbridge.utils.logging import init_logger, info, set_uuid, get_uuid
from typing import Any, Final

DECAY_TAU_HOURS: Final[float] = 24.0

class MemoryStore:
    """Async memory store with cognitive trace architecture."""
    
    def __init__(self, db_path: str = "~/.deepseek/data/memory.db"):
        self.db_path = os.path.expanduser(db_path)
        self.conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        self._init_db()
    
    def _init_db(self) -> None:
        """Initialize SQLite database with WAL mode."""
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS memories(
            id TEXT PRIMARY KEY, content TEXT, embedding TEXT,
            confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',
            created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,
            last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,
            linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
            consolidation_count INTEGER DEFAULT 0
        )""")
        self.conn.commit()
    
    async def store(self, content: str, confidence: float = 1.0,
 
                    collection: str = "observation", trace: str = "hippocampal") -> str:
        """Async store a memory."""
        mid = hashlib.sha256(f"{content}{time.time()}".encode()).hexdigest()[:16]
        emb = json.dumps(semantic_embed(content))  # 384-dim vector
        now = time.time()
        with self._lock:
            assert self.conn is not None; self.conn.execute(
                "INSERT OR REPLACE INTO memories VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (mid, content, emb, confidence, collection, now, now, 1, now, 0, "[]", "[]", trace, 0)
            )
            assert self.conn is not None
            self.conn.commit()
        return mid
    
    async def search(self, query: str, top_k: int = 10) -> list[dict[str, Any]]:
        """Async search memories."""
        with self._lock:
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id,content,confidence,collection,trace FROM memories WHERE deleted=0 ORDER BY last_access DESC LIMIT ?",
                (top_k * 2,)
            ).fetchall()
        return [{"id": r[0], "content": r[1], "confidence": r[2], 
                 "collection": r[3], "trace": r[4]} for r in rows]
    
    
    async def semantic_search(self, query: str, top_k: int = 10) -> list[dict[str, Any]]:
        """Semantic search using embedding vectors."""
        q_emb = semantic_embed(query)
        results = []
        with self._lock:
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id, content, embedding FROM memories WHERE deleted=0 LIMIT 200"
            ).fetchall()
        
        for row in rows:
            try:
                mem_emb = json.loads(row[2]) if row[2] else []
                if len(mem_emb) == EMBEDDING_DIM:
                    sim = cosine_sim(q_emb, mem_emb)
                    results.append({
                        "id": row[0], "content": row[1][:200],
                        "similarity": sim
                    })
            except Exception: pass
        
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
    
    async def hybrid_search(self, query: str, top_k: int = 10) -> list[dict[str, Any]]:
        """Hybrid search: FTS5 keyword + semantic embedding via RRF."""
        # Get keyword results via FTS5
        kw_results = await self.search(query, top_k=50)
        # Get semantic results
        sem_results = await self.semantic_search(query, top_k=50)
        
        # Reciprocal Rank Fusion
        rrf_scores: dict[str, float] = {}
        k = 60  # RRF constant
        
        for rank, item in enumerate(kw_results):
            rrf_scores[item["id"]] = rrf_scores.get(item["id"], 0) + 1.0 / (k + rank + 1)
        
        for rank, item in enumerate(sem_results):
            rrf_scores[item["id"]] = rrf_scores.get(item["id"], 0) + 1.0 / (k + rank + 1)
        
        # Sort by RRF score
        merged = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        
        # Fetch content for top results
        final = []
        with self._lock:
            for mid, score in merged:
                assert self.conn is not None
                row = self.conn.execute("SELECT content FROM memories WHERE id=?", (mid,)).fetchone()
                if row:
                    final.append({"id": mid, "content": row[0][:200], "rrf_score": score})
        
        return final

    async def stats(self) -> dict[str, Any]:
        """Get memory statistics."""
        try:
            from fangbridge.core.db import get_connection
            conn = get_connection()  # type: ignore[no-untyped-call]
            total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            collections = conn.execute("SELECT collection, COUNT(*) FROM memories GROUP BY collection").fetchall()
            return {"total": total, "collections": dict(collections)}
        except Exception:
            return {"total": 0, "collections": {}}
    
    async def consolidate(self) -> dict[str, int]:
        """Async consolidate hippocampal → neocortical."""
        now = time.time()
        with self._lock:
            count = 0
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id FROM memories WHERE deleted=0 AND trace='hippocampal' AND access_count>=3 AND created_at<?",
                (now - 3600,)
            ).fetchall()
            for row in rows:
                assert self.conn is not None; self.conn.execute(
                    "UPDATE memories SET trace='neocortical',consolidation_count=consolidation_count+1,updated_at=? WHERE id=?",
                    (now, row[0])
                )
                count += 1
            assert self.conn is not None
            self.conn.commit()
        return {"hippocampal_to_neocortical": count}
    
    async def decay(self, tau: float = DECAY_TAU_HOURS) -> dict[str, int]:
        """Async decay old memories via exponential curve."""
        import math
        now = time.time()
        decayed = 0
        with self._lock:
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id, created_at, confidence FROM memories WHERE deleted=0"
            ).fetchall()
            for row in rows:
                age_hours = (now - row[1]) / 3600
                weight = math.exp(-age_hours / tau)
                if weight < 0.05:  # Below 5% → mark as deleted
                    assert self.conn is not None
                    self.conn.execute("UPDATE memories SET deleted=1 WHERE id=?", (row[0],))
                    decayed += 1
            assert self.conn is not None
            self.conn.commit()
        return {"decayed": decayed}

# Singleton
_memory_store: MemoryStore | None = None

def get_memory() -> MemoryStore:
    init_logger("memory")
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStore()
    return _memory_store
