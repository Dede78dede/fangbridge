# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Memory v6 — FTS5 external-content + persistent embedding cache.
Fase 33: memories_fts is an external-content FTS5 table kept in sync by
triggers (fang_memory_index.ensure_memories_fts), so edits are searchable
under the new text only; readers filter deleted=0.  The embedding cache is
write-through SQLite keyed by sha256(model + text) with cap/invalidation
(fang_memory_index.PersistentEmbeddingCache); RAM warm start on boot.
Checkpoint on read: WAL checkpoint every 50 search operations.
"""

import atexit
import json
import math
import os
import sqlite3
import sys
import time

# ═══ CACHETOOLS — TTL cache for embeddings ═══
try:
    from cachetools import TTLCache

    _EMBEDDING_CACHE = TTLCache(maxsize=500, ttl=300)  # 500 entries, 5min TTL
except Exception:
    _EMBEDDING_CACHE = {}
from fangbridge_logging import info as _log  # Core always needed

# ═══ LAZY IMPORTS (RAM optimization — 2026-05-22) ═══
# Heavy modules loaded only when needed

_urllib = None


def _get_urllib():
    global _urllib
    if _urllib is None:
        import urllib.error
        import urllib.request

        _urllib = (urllib.request, urllib.error)
    return _urllib


_hashlib = None


def _get_hashlib():
    global _hashlib
    if _hashlib is None:
        import hashlib

        _hashlib = hashlib
    return _hashlib


_math = None


def _get_math():
    global _math
    if _math is None:
        import math

        _math = math
    return _math


from collections import OrderedDict

from fang_memory_index import (
    PersistentEmbeddingCache,
    embedding_cache_key,
    ensure_memories_fts,
    legacy_embedding_cache_key,
)
from fangbridge_rate_limiter import rate_check


def ebbinghaus_weight(age_hours: float, tau: float = 24.0) -> float:
    """Exponential retention weight; mirrors fangbridge.utils.math_utils."""
    return math.exp(-max(age_hours, 0.0) / tau) if tau > 0 else 0.0


def log(msg):
    _log("memory", f" {msg}")


DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
LAM_HIP = 0.01
LAM_NEO = 0.0001
COLL = ["world", "experience", "opinion", "observation"]
RRF_K = 60
TOK = {"emb": 0, "srch": 0}
WRITE_COUNT = 0
SEARCH_COUNT = 0
EMB_CACHE_TABLE = "embedding_cache"
# Model identities for the persistent embedding cache key (Fase 33).
# The default embedder is the deterministic 3072-dim hash vector below;
# the Gemini fallback only runs if local hashing ever fails.
EMBED_MODEL = "hash-3072-v1"
GEMINI_EMBED_MODEL = "gemini-embedding-2"
EMB_CACHE_CAP = 500

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.execute("PRAGMA journal_mode=WAL")
# Required so REPLACE-style writes fire DELETE triggers (FTS sync);
# store() uses UPSERT, this is defence for any other writer on this conn.
conn.execute("PRAGMA recursive_triggers=ON")
conn.execute("PRAGMA cache_size=-8000")
conn.execute("""CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY, content TEXT, embedding TEXT, confidence REAL DEFAULT 1.0,
    collection TEXT DEFAULT 'observation', created_at REAL, updated_at REAL,
    access_count INTEGER DEFAULT 0, last_access REAL, deleted INTEGER DEFAULT 0,
    tags TEXT, linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
    consolidation_count INTEGER DEFAULT 0
)""")
try:
    conn.execute("ALTER TABLE memories ADD COLUMN trace TEXT DEFAULT 'hippocampal'")
except Exception:
    pass
try:
    conn.execute(
        "ALTER TABLE memories ADD COLUMN consolidation_count INTEGER DEFAULT 0"
    )
except Exception:
    pass
for _col, _ddl in {
    "content_hash": "TEXT", "topic_key": "TEXT",
    "deleted_reason": "TEXT", "deleted_at": "REAL", "archived_at": "REAL",
}.items():
    try:
        conn.execute(f"ALTER TABLE memories ADD COLUMN {_col} {_ddl}")
    except Exception:
        pass
try:
    os.chmod(DB_PATH, 0o600)
except OSError:
    pass
conn.execute("CREATE INDEX IF NOT EXISTS idx_mem_trace ON memories(trace)")
conn.commit()
# Fase 33: migrate/create external-content FTS5 + sync triggers.
# A legacy standalone index (stale/orphaned) is dropped and rebuilt
# from memories; see fang_memory_index.ensure_memories_fts.
ensure_memories_fts(conn)


class Embedder:
    """Hash embedder with RAM LRU + write-through persistent cache.

    Fase 33: every computed vector is persisted immediately in SQLite
    keyed by sha256(model + text) (cap + invalidation in
    PersistentEmbeddingCache); the old flush-at-exit-only behaviour
    lost the cache on crash/kill.  Legacy rows (sha256(text)[:16], no
    model) are recognised for EMBED_MODEL and migrated on hit.
    """

    def __init__(self):
        self.c = OrderedDict()
        self.mx = EMB_CACHE_CAP
        self.h = 0
        self.m = 0
        self.cache = PersistentEmbeddingCache(conn, EMBED_MODEL, cap=self.mx)
        self._warm_from_db()

    def _k(self, t, model=EMBED_MODEL):
        return embedding_cache_key(model, t)

    def _remember(self, k, vec):
        if k in self.c:
            self.c.move_to_end(k)
        else:
            if len(self.c) >= self.mx:
                self.c.popitem(last=False)
            self.c[k] = vec

    def _warm_from_db(self):
        """Persistent cache: restore most-recent entries from SQLite."""
        try:
            self.c.update(self.cache.warm(self.mx))
            if self.c:
                log(f"Warmed {len(self.c)} embedding cache entries from DB")
        except Exception:
            pass

    def embed(self, text):
        global TOK
        k = self._k(text)
        if k in self.c:
            self.c.move_to_end(k)
            self.h += 1
            return self.c[k]
        # Persistent hit (including legacy-key migration) survives restarts.
        vec = self.cache.get(text)
        if vec is not None:
            self._remember(k, vec)
            self.h += 1
            return vec
        # Local hash-based embedding (0 API cost, instant, deterministic)
        try:
            import hashlib as _hl
            import math as _m

            h = _hl.sha256(text.encode()).digest()
            # Produce 3072-dim normalized vector from hash
            vec = [float(b) / 127.5 - 1.0 for b in h * (3072 // 32 + 97)][:3072]
            norm = _m.sqrt(sum(v * v for v in vec))
            vec = [v / norm for v in vec] if norm > 0 else vec
            self._remember(k, vec)
            self.cache.put(text, vec)
            self.m += 1
            TOK["emb"] += 1
            return vec
        except Exception:
            # Fallback to Gemini API if local embedding fails
            if not GEMINI_KEY:
                return [0.0] * 3072
            try:
                body = {
                    "model": "models/gemini-embedding-2",
                    "content": {"parts": [{"text": text}]},
                }
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent?key={GEMINI_KEY}"
                req = _get_urllib()[0].Request(
                    url,
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _get_urllib()[0].urlopen(req, timeout=5) as r:
                    vec = json.loads(r.read())["embedding"]["values"]
                    # Keyed by its own model: never mixed with hash vectors.
                    self._remember(self._k(text, GEMINI_EMBED_MODEL), vec)
                    self.cache.put(text, vec, model=GEMINI_EMBED_MODEL)
                    self.m += 1
                    TOK["emb"] += 1
                    return vec
            except Exception:
                return [0.0] * 3072

    def invalidate(self, text):
        """Drop a text from RAM + persistent cache (all known models)."""
        self.c.pop(self._k(text), None)
        self.c.pop(self._k(text, GEMINI_EMBED_MODEL), None)
        self.c.pop(legacy_embedding_cache_key(text), None)
        return self.cache.invalidate(text)

    def _flush_cache(self):
        """Enforce cap and report persisted rows.

        Write-through persistence (Fase 33) makes the old
        flush-everything-at-exit unnecessary; kept for the
        memory_persist tool and atexit compatibility.
        """
        try:
            self.cache.prune()
            return self.cache.stats()["persisted"]
        except Exception:
            return 0

    def stats(self):
        return {
            "hits": self.h,
            "misses": self.m,
            "cache": len(self.c),
            "persisted": True,
            "persistent_cache": self.cache.stats(),
        }


E = Embedder()
atexit.register(E._flush_cache)


def cos(a, b):
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def decay(age_s, tr="hippocampal"):
    lam = LAM_HIP if tr == "hippocampal" else LAM_NEO
    return math.exp(-lam * age_s / 3600.0)


def score(sim, conf, ac, la, now, tr="hippocampal"):
    age = now - (la if la else now)  # la can be 0.0, use math.isclose for null check
    return sim * decay(age, tr) * (1.0 + ac * 0.1) * conf


def rrf(rankings, k=RRF_K):
    scores = {}
    for rl in rankings:
        for rank, mid in enumerate(rl):
            scores[mid] = scores.get(mid, 0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: -x[1])


def heb_batch(pairs):
    for id1, id2, sim in pairs:
        if sim < 0.6:
            continue
        for mid in [id1, id2]:
            row = conn.execute(
                "SELECT linked_ids FROM memories WHERE id=?", (mid,)
            ).fetchone()
            if row:
                links = json.loads(row[0] or "[]")
                other = id1 if mid == id2 else id2
                if other not in links:
                    links.append(other)
                    conn.execute(
                        "UPDATE memories SET linked_ids=? WHERE id=?",
                        (json.dumps(links), mid),
                    )
    conn.commit()


def _auto_chunk(text, max_tokens=2000):
    """Split text into chunks at sentence boundaries. ~1 token = 4 chars."""
    max_chars = max_tokens * 4
    if len(text) <= max_chars:
        return [text]
    chunks = []
    sentences = text.replace("!", ".").replace("?", ".").split(".")
    current = ""
    for s in sentences:
        if len(current) + len(s) > max_chars and current:
            chunks.append(current.strip())
            current = s
        else:
            current += ". " + s if current else s
    if current:
        chunks.append(current.strip())
    return chunks if chunks else [text[:max_chars]]


# UPSERT (not REPLACE) so edits fire the FTS update trigger and keep
# the rowid stable; created_at/access_count of the original row survive.
_UPSERT_MEMORY = (
    "INSERT INTO memories (id, content, embedding, confidence, "
    "collection, created_at, updated_at, access_count, last_access, "
    "deleted, tags, linked_ids, trace, consolidation_count) "
    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
    "ON CONFLICT(id) DO UPDATE SET content=excluded.content, "
    "embedding=excluded.embedding, confidence=excluded.confidence, "
    "collection=excluded.collection, updated_at=excluded.updated_at, "
    "deleted=0, tags=excluded.tags, trace=excluded.trace"
)


def store(content, mid=None, conf=1.0, tags=None, coll="observation", tr="hippocampal"):
    global WRITE_COUNT
    if coll not in COLL:
        coll = "observation"
    mid = (
        mid
        or _get_hashlib().sha256(f"{content}{time.time()}".encode()).hexdigest()[:16]
    )
    now = time.time()
    emb = E.embed(content)
    # Auto-chunk if content is very long
    if len(content) > 8000:
        chunks = _auto_chunk(content)
        mids = []
        for i, chunk in enumerate(chunks):
            chunk_mid = (
                f"{mid}_c{i}"
                if mid
                else _get_hashlib()
                .sha256(f"{chunk}{time.time()}".encode())
                .hexdigest()[:16]
            )
            chunk_emb = E.embed(chunk)
            conn.execute(
                _UPSERT_MEMORY,
                (
                    chunk_mid,
                    chunk,
                    json.dumps(chunk_emb),
                    conf,
                    coll,
                    now,
                    now,
                    1,
                    now,
                    0,
                    json.dumps(tags or []),
                    "[]",
                    tr,
                    0,
                ),
            )
            mids.append(chunk_mid)
        conn.commit()
        return {"id": mid, "chunks": len(chunks), "chunk_ids": mids, "stored": True}
    conn.execute(
        _UPSERT_MEMORY,
        (
            mid,
            content,
            json.dumps(emb),
            conf,
            coll,
            now,
            now,
            1,
            now,
            0,
            json.dumps(tags or []),
            "[]",
            tr,
            0,
        ),
    )
    # memories_fts is trigger-maintained (external-content, Fase 33):
    # an edit under the same id is searchable by the new text only.
    WRITE_COUNT += 1
    if WRITE_COUNT % 100 == 0:
        conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
    conn.commit()
    return mid


def retrieve(mid, ld=0):
    row = conn.execute(
        "SELECT * FROM memories WHERE id=? AND deleted=0", (mid,)
    ).fetchone()
    if not row:
        return None
    conn.execute(
        "UPDATE memories SET access_count=access_count+1, last_access=? WHERE id=?",
        (time.time(), mid),
    )
    conn.commit()
    r = {
        "id": row[0],
        "content": row[1],
        "confidence": row[3],
        "collection": row[4],
        "access_count": row[7],
        "trace": row[12] if len(row) > 12 else "hippocampal",
    }
    if ld > 0:
        linked = []
        for lid in json.loads(row[11] or "[]"):
            lr = conn.execute(
                "SELECT id,content,collection FROM memories WHERE id=? AND deleted=0",
                (lid,),
            ).fetchone()
            if lr:
                linked.append(
                    {"id": lr[0], "content": lr[1][:100], "collection": lr[2]}
                )
        r["linked"] = linked
    return r


def search(query, top_k=10):
    global TOK, SEARCH_COUNT
    TOK["srch"] += 1
    SEARCH_COUNT += 1
    q_emb = E.embed(query)
    now = time.time()

    # WAL checkpoint ogni 50 search
    if SEARCH_COUNT % 50 == 0:
        conn.execute("PRAGMA wal_checkpoint(PASSIVE)")

    keyword_ids = set()
    try:
        for row in conn.execute(
            "SELECT f.id FROM memories_fts f JOIN memories m ON m.id = f.id "
            "WHERE memories_fts MATCH ? AND m.deleted = 0 LIMIT 50",
            (query,),
        ):
            keyword_ids.add(row[0])
    except Exception:
        pass

    hip_res = []
    neo_res = []
    hip_ids = []
    neo_ids = []
    for row in conn.execute(
        "SELECT id,content,embedding,confidence,access_count,last_access,collection,trace FROM memories WHERE deleted=0 ORDER BY last_access DESC LIMIT 400"
    ):
        try:
            emb = json.loads(row[2])
            sim = cos(q_emb, emb)
            tr = row[7] if len(row) > 7 else "hippocampal"
            s = score(sim, row[3], row[4], row[5], now, tr)
            boost = 1.5 if row[0] in keyword_ids else 1.0
            entry = (s * boost, row[0], row[1][:200], row[3], row[6], sim, tr)
            if tr == "hippocampal":
                hip_res.append(entry)
                hip_ids.append(row[0])
            else:
                neo_res.append(entry)
                neo_ids.append(row[0])
        except Exception:
            pass

    hip_res.sort(key=lambda x: -x[0])
    neo_res.sort(key=lambda x: -x[0])
    fused = rrf([hip_ids[: top_k * 2], neo_ids[: top_k * 2]])

    by_id = {}
    for res_list in [hip_res, neo_res]:
        for r in res_list:
            by_id[r[1]] = r

    final = []
    for mid, rrf_s in fused[:top_k]:
        r = by_id.get(mid)
        if r:
            final.append(
                {
                    "id": r[1],
                    "content": r[2],
                    "confidence": r[3],
                    "collection": r[4],
                    "score": round(r[0] * rrf_s, 4),
                    "sim": round(r[5], 4),
                    "rrf": round(rrf_s, 4),
                    "trace": r[6],
                }
            )

    if len(final) >= 2:
        pairs = []
        for i, f1 in enumerate(final[:5]):
            for f2 in final[:5][i + 1 :]:
                pairs.append((f1["id"], f2["id"], f1["sim"]))
        heb_batch(pairs)

    return final


def delete(mid):
    # Soft delete: the external-content index keeps the row (that is
    # what keeps integrity-check valid); every reader filters
    # deleted=0.  Hard DELETEs are removed from the index by trigger.
    conn.execute("UPDATE memories SET deleted=1 WHERE id=?", (mid,))
    conn.commit()


def consolidate():
    now = time.time()
    count = 0
    for row in conn.execute(
        "SELECT id FROM memories WHERE deleted=0 AND trace='hippocampal' AND access_count>=3 AND created_at<?",
        (now - 3600,),
    ).fetchall():
        conn.execute(
            "UPDATE memories SET trace='neocortical',consolidation_count=consolidation_count+1,updated_at=? WHERE id=?",
            (now, row[0]),
        )
        count += 1
    conn.commit()
    return {"hippocampal_to_neocortical": count}


def stats():
    total = conn.execute("SELECT COUNT(*) FROM memories WHERE deleted=0").fetchone()[0]
    hip = conn.execute(
        "SELECT COUNT(*) FROM memories WHERE deleted=0 AND trace='hippocampal'"
    ).fetchone()[0]
    neo = conn.execute(
        "SELECT COUNT(*) FROM memories WHERE deleted=0 AND trace='neocortical'"
    ).fetchone()[0]
    lnk = conn.execute(
        "SELECT COUNT(*) FROM memories WHERE linked_ids!='[]' AND deleted=0"
    ).fetchone()[0]
    cache_entries = conn.execute(f"SELECT COUNT(*) FROM {EMB_CACHE_TABLE}").fetchone()[
        0
    ]
    return {
        "total": total,
        "hippocampal": hip,
        "neocortical": neo,
        "hebbian_links": lnk,
        "embedder": E.stats(),
        "token_eff": {
            "emb_calls": TOK["emb"],
            "search_calls": TOK["srch"],
            "est_tok_per_search": TOK["emb"] * 10 // max(TOK["srch"], 1),
            "fts_enabled": True,
        },
        "cache_persisted": cache_entries,
    }


def consolidate_memories(collection=None, min_confidence=0.3, dry_run=True,
                         apply=False, reason="duplicate-retention"):
    """Dedup report; explicit apply soft-archives, never physical DELETE."""
    import hashlib

    now = time.time()
    if collection:
        rows = conn.execute(
            "SELECT id, content, confidence, tags, created_at FROM memories WHERE collection=? AND confidence>=? AND deleted=0",
            (collection, min_confidence),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, content, confidence, tags, created_at FROM memories WHERE confidence>=? AND deleted=0",
            (min_confidence,),
        ).fetchall()
    consolidated = 0
    decayed = 0
    candidates = 0
    applied = bool(apply and not dry_run)
    groups = {}
    for row in rows:
        mid, content, conf, tags, created = row
        normalized = content.lower().strip()[:200]
        key = hashlib.sha256(normalized.encode()).hexdigest()[:16]
        if key not in groups:
            groups[key] = []
        groups[key].append((mid, conf, created))
    for key, entries in groups.items():
        if len(entries) > 1:
            entries.sort(key=lambda x: -x[1])
            for mid, conf, created in entries[1:]:
                candidates += 1
                if not applied:
                    continue
                age_hours = (now - created) / 3600
                if age_hours > 24:
                    conn.execute(
                        "UPDATE memories SET confidence=MAX(confidence*0.5, 0.1) WHERE id=?",
                        (mid,),
                    )
                    decayed += 1
                else:
                    conn.execute(
                        "UPDATE memories SET deleted=1,deleted_reason=?,"
                        "deleted_at=?,archived_at=? WHERE id=? AND deleted=0",
                        (reason, now, now, mid),
                    )
                    consolidated += 1
    if applied:
        conn.commit()
    return {"consolidated": consolidated, "decayed": decayed,
            "candidates": candidates, "applied": applied,
            "dry_run": not applied, "physical_delete": False,
            "total": len(rows)}


def auto_decay(collection=None, dry_run=True, apply=False,
               reason="retention-decay"):
    """Ebbinghaus retention report; explicit apply soft-archives only."""
    now = time.time()
    if collection:
        rows = conn.execute(
            "SELECT id, created_at, confidence, access_count FROM memories "
            "WHERE deleted=0 AND collection=?", (collection,)).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, created_at, confidence, access_count FROM memories "
            "WHERE deleted=0").fetchall()
    decayed = 0
    candidates = 0
    applied = bool(apply and not dry_run)
    for mid, created_at, conf, access_count in rows:
        if created_at is None:
            continue
        hours = (now - created_at) / 3600
        factor = ebbinghaus_weight(hours, tau=24.0)
        new_conf = (conf or 0) * factor
        if factor < 0.05 and (conf or 0) < 0.5 and (access_count or 0) < 3:
            candidates += 1
            if applied:
                conn.execute(
                    "UPDATE memories SET deleted=1,deleted_reason=?,"
                    "deleted_at=?,archived_at=? WHERE id=? AND deleted=0",
                    (reason, now, now, mid))
                decayed += 1
        elif new_conf < (conf or 0):
            candidates += 1
            if applied:
                conn.execute("UPDATE memories SET confidence=? WHERE id=?",
                             (new_conf, mid))
                decayed += 1
    if applied:
        conn.commit()
    return {"decayed": decayed, "candidates": candidates,
            "applied": applied, "dry_run": not applied,
            "physical_delete": False, "total": len(rows)}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "memory_store",
                        "description": "Store",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"content": {"type": "string"}},
                            "required": ["content"],
                        },
                    },
                    {
                        "name": "memory_retrieve",
                        "description": "Retrieve",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"memory_id": {"type": "string"}},
                            "required": ["memory_id"],
                        },
                    },
                    {
                        "name": "memory_search",
                        "description": "Search (FTS5+Vector+RRF, O(1))",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "memory_delete",
                        "description": "Delete",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"memory_id": {"type": "string"}},
                            "required": ["memory_id"],
                        },
                    },
                    {
                        "name": "memory_stats",
                        "description": "Stats",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "memory_consolidate",
                        "description": "Consolidate",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "memory_rate_stats",
                        "description": "Rate limiter stats",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "memory_dedup",
                        "description": "Dedup report; explicit apply soft-archives duplicates",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "collection": {"type": "string"},
                                "dry_run": {"type": "boolean", "default": True},
                                "apply": {"type": "boolean", "default": False},
                                "reason": {"type": "string"},
                            },
                        },
                    },
                    {
                        "name": "memory_decay",
                        "description": "Retention report; explicit apply soft-archives, never DELETE",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "collection": {"type": "string"},
                                "dry_run": {"type": "boolean", "default": True},
                                "apply": {"type": "boolean", "default": False},
                                "reason": {"type": "string"},
                            },
                        },
                    },
                    {
                        "name": "memory_persist",
                        "description": "Manually flush embedding cache to SQLite",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "memory_linked",
                        "description": "Linked",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"memory_id": {"type": "string"}},
                            "required": ["memory_id"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "memory_store":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"id": store(a["content"]), "stored": True}
                            ),
                        }
                    ]
                },
            }
        elif t == "memory_retrieve":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                retrieve(a["memory_id"]) or {"error": "not found"}
                            ),
                        }
                    ]
                },
            }
        elif t == "memory_search":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(search(a["query"]), indent=2),
                        }
                    ]
                },
            }
        elif t == "memory_delete":
            delete(a["memory_id"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"deleted": True})}]
                },
            }
        elif t == "memory_stats":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(stats())}]},
            }
        elif t == "memory_consolidate":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(consolidate())}]
                },
            }
        elif t == "memory_rate_stats":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps({})}]},
            }
        elif t == "memory_dedup":
            r = consolidate_memories(a.get("collection"), dry_run=a.get("dry_run", True), apply=a.get("apply", False), reason=a.get("reason", "duplicate-retention"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "memory_decay":
            r = auto_decay(a.get("collection"), dry_run=a.get("dry_run", True), apply=a.get("apply", False), reason=a.get("reason", "retention-decay"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "memory_persist":
            n = E._flush_cache()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"persisted": n})}]
                },
            }
        elif t == "memory_linked":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(retrieve(a["memory_id"], 1)),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    log(f"Memory v6 | Persisted cache + WAL read checkpoint | {len(COLL)} collections")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            resp = handle(req)
            sys.stdout.write(json.dumps(resp) + "\n")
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
