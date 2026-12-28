"""Fase 33 — memory debts: FTS5 edit sync, persistent embedding cache,
incremental orchestrator log reading.

No network, no Ollama, no model download: embedding computation is a
mock, log/memory fixtures live in tmp_path, and the MCP memory server
is exercised in a subprocess with HOME redirected to tmp_path so the
live memory.db is never touched.
"""

import asyncio
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
MCP_DIR = REPO / "mcp-servers"
sys.path.insert(0, str(MCP_DIR))

from fang_log_tail import IncrementalLogReader  # noqa: E402
from fang_memory_index import (  # noqa: E402
    PersistentEmbeddingCache,
    embedding_cache_key,
    ensure_memories_fts,
    fts_integrity_check,
    legacy_embedding_cache_key,
)

MEMORIES_DDL = """CREATE TABLE memories(
    id TEXT PRIMARY KEY, content TEXT, embedding TEXT,
    confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',
    created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,
    last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,
    linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
    consolidation_count INTEGER DEFAULT 0)"""


def _mem_conn(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.execute(MEMORIES_DDL)
    return conn


def _fts_ids(conn, term):
    return [
        r[0]
        for r in conn.execute(
            "SELECT f.id FROM memories_fts f JOIN memories m ON m.id=f.id "
            "WHERE memories_fts MATCH ? AND m.deleted=0",
            (f'"{term}"',),
        )
    ]


# ------------------------------------------------------------------ FTS5


def test_fts_migration_repairs_legacy_standalone_index():
    conn = _mem_conn()
    conn.execute(
        "CREATE VIRTUAL TABLE memories_fts USING fts5(id, content, "
        "content_rowid='rowid')"
    )
    conn.execute("INSERT INTO memories(id,content) VALUES('a','alpha beta')")
    conn.execute("INSERT INTO memories(id,content) VALUES('b','gamma delta')")
    # Legacy index: stale text for a, orphan row, b missing entirely.
    conn.execute("INSERT INTO memories_fts(id,content) VALUES('a','stale text')")
    conn.execute("INSERT INTO memories_fts(id,content) VALUES('ghost','orphan')")
    conn.commit()

    report = ensure_memories_fts(conn)
    assert report == {"migrated": True, "indexed": 2, "memories": 2}
    assert _fts_ids(conn, "alpha") == ["a"]
    assert _fts_ids(conn, "gamma") == ["b"]
    assert _fts_ids(conn, "stale") == []
    assert _fts_ids(conn, "orphan") == []
    assert fts_integrity_check(conn)
    # Idempotent: second ensure does not rebuild.
    assert ensure_memories_fts(conn)["migrated"] is False


def test_fts_edit_soft_and_hard_delete():
    conn = _mem_conn()
    ensure_memories_fts(conn)
    conn.execute("INSERT INTO memories(id,content) VALUES('a','alpha beta')")
    conn.commit()
    assert _fts_ids(conn, "alpha") == ["a"]

    # Edit: new text searchable, old text not.
    conn.execute("UPDATE memories SET content='epsilon zeta' WHERE id='a'")
    conn.commit()
    assert _fts_ids(conn, "alpha") == []
    assert _fts_ids(conn, "epsilon") == ["a"]

    # UPSERT edit (the store() path).
    conn.execute(
        "INSERT INTO memories(id,content) VALUES('a','theta iota') "
        "ON CONFLICT(id) DO UPDATE SET content=excluded.content"
    )
    conn.commit()
    assert _fts_ids(conn, "epsilon") == []
    assert _fts_ids(conn, "theta") == ["a"]

    # Soft delete: filtered by readers, index stays integrity-valid.
    conn.execute("UPDATE memories SET deleted=1 WHERE id='a'")
    conn.commit()
    assert _fts_ids(conn, "theta") == []
    assert fts_integrity_check(conn)

    # Undelete + hard delete.
    conn.execute("UPDATE memories SET deleted=0 WHERE id='a'")
    conn.commit()
    assert _fts_ids(conn, "theta") == ["a"]
    conn.execute("DELETE FROM memories WHERE id='a'")
    conn.commit()
    assert _fts_ids(conn, "theta") == []
    assert fts_integrity_check(conn)


def test_src_db_ensure_converges_with_mcp_module():
    from fangbridge.core.db import ensure_memories_fts as src_ensure

    conn = _mem_conn()
    src_ensure(conn)
    triggers = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'"
        )
    }
    assert triggers == {"memories_fts_ai", "memories_fts_ad", "memories_fts_au"}
    conn.execute("INSERT INTO memories(id,content) VALUES('x','kaprekar 6174')")
    conn.commit()
    assert _fts_ids(conn, "kaprekar") == ["x"]


def test_memory_store_search_and_update(tmp_path):
    from fangbridge.core.memory import MemoryStore

    store = MemoryStore(db_path=str(tmp_path / "memory.db"))

    async def run():
        mid = await store.store("alpha beta memory", memory_id="m1")
        assert [r["id"] for r in await store.search("alpha")] == ["m1"]
        assert await store.update(mid, "epsilon zeta memory")
        assert await store.search("alpha") == []
        assert [r["id"] for r in await store.search("epsilon")] == ["m1"]
        # Edit via store(memory_id=...) too.
        await store.store("theta iota memory", memory_id="m1")
        assert await store.search("epsilon") == []
        assert [r["id"] for r in await store.search("theta")] == ["m1"]
        # Hybrid search keyword leg is the real FTS search now.
        hybrid = await store.hybrid_search("theta")
        assert hybrid and hybrid[0]["id"] == "m1"

    asyncio.run(run())


# ------------------------------------------------------- embedding cache


def test_embedding_cache_persists_across_restart(tmp_path):
    db = str(tmp_path / "cache.db")
    calls = []

    def mock_embed(text):
        calls.append(text)
        return [0.1, 0.2, 0.3]

    conn = sqlite3.connect(db)
    cache = PersistentEmbeddingCache(conn, "mock-model-v1", cap=10)
    assert cache.get_or_compute("hello", mock_embed) == [0.1, 0.2, 0.3]
    assert cache.get_or_compute("hello", mock_embed) == [0.1, 0.2, 0.3]
    assert calls == ["hello"]
    conn.close()

    # Simulated restart: new connection + cache, still a hit.
    conn2 = sqlite3.connect(db)
    cache2 = PersistentEmbeddingCache(conn2, "mock-model-v1", cap=10)
    assert cache2.get("hello") == [0.1, 0.2, 0.3]
    assert cache2.stats()["persisted"] == 1
    conn2.close()


def test_embedding_cache_model_separation_and_invalidation():
    conn = sqlite3.connect(":memory:")
    cache = PersistentEmbeddingCache(conn, "model-a", cap=10)
    cache.put("same text", [1.0], model="model-a")
    cache.put("same text", [2.0], model="model-b")
    assert cache.get("same text", model="model-a") == [1.0]
    assert cache.get("same text", model="model-b") == [2.0]
    # Keys really are hash(model + text).
    keys = {r[0] for r in conn.execute("SELECT text_hash FROM embedding_cache")}
    assert keys == {
        embedding_cache_key("model-a", "same text"),
        embedding_cache_key("model-b", "same text"),
    }
    cache.invalidate("same text", model="model-a")
    assert cache.get("same text", model="model-a") is None
    assert cache.get("same text", model="model-b") == [2.0]
    assert cache.invalidate_model("model-b") == 1
    assert cache.stats()["persisted"] == 0


def test_embedding_cache_cap_evicts_lru():
    conn = sqlite3.connect(":memory:")
    cache = PersistentEmbeddingCache(conn, "m", cap=3)
    for i in range(5):
        cache.put(f"text-{i}", [float(i)])
        time.sleep(0.002)
    assert cache.stats()["persisted"] == 3
    assert cache.get("text-0") is None
    assert cache.get("text-4") == [4.0]


def test_embedding_cache_legacy_row_migrates_on_hit():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE embedding_cache(text_hash TEXT PRIMARY KEY, "
        "embedding BLOB, created_at REAL)"
    )
    conn.execute(
        "INSERT INTO embedding_cache VALUES(?,?,?)",
        (legacy_embedding_cache_key("old text"), json.dumps([9.0]), time.time()),
    )
    conn.commit()
    cache = PersistentEmbeddingCache(conn, "hash-3072-v1", cap=10)
    assert cache.get("old text") == [9.0]
    rows = conn.execute(
        "SELECT text_hash, model FROM embedding_cache"
    ).fetchall()
    assert rows == [(embedding_cache_key("hash-3072-v1", "old text"), "hash-3072-v1")]
    # A different model must not be served the legacy vector.
    assert cache.get("never seen", model="other-model") is None


def test_embed_cached_uses_model_identity(monkeypatch):
    from fangbridge.utils import embedding

    monkeypatch.setattr(embedding, "MODEL_PATH", "/nonexistent/model.onnx")
    monkeypatch.setattr(embedding, "_onnx_session", None)
    monkeypatch.setattr(embedding, "_onnx_loaded", False)
    assert embedding.model_id() == embedding.HASH_MODEL_ID

    seen = {}

    class FakeCache:
        def get_or_compute(self, text, compute, model=None):
            seen["model"] = model
            return compute(text)

    vec = embedding.embed_cached("hello", FakeCache())
    assert len(vec) == embedding.EMBEDDING_DIM
    assert seen["model"] == embedding.HASH_MODEL_ID


# ------------------------------------------------------------ log reader


def _write_log(path, lines):
    with open(path, "a") as f:
        for line in lines:
            f.write(line + "\n")


def test_incremental_log_reader_append_partial_rotation_truncation(tmp_path):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log = log_dir / "app.log"
    now = time.time()
    _write_log(
        log,
        [
            json.dumps({"ts": now, "msg": "first"}),
            json.dumps({"ts": now - 90000, "msg": "too old"}),
            "plain ERROR boom",
            "plain info ignored",
        ],
    )
    state = tmp_path / "state" / "offsets.json"
    reader = IncrementalLogReader(str(log_dir), str(state))

    entries = reader.read_new(hours=24)
    texts = [str(e["entry"]) for e in entries]
    assert any("first" in t for t in texts)
    assert any("ERROR boom" in t for t in texts)
    assert not any("too old" in t for t in texts)
    assert state.exists()

    # Second call: nothing new, and (nearly) nothing read.
    assert reader.read_new(hours=24) == []
    assert reader.bytes_read_last == 0

    # Append + partial line: partial is held back until completed.
    _write_log(log, [json.dumps({"ts": now, "msg": "second"})])
    with open(log, "a") as f:
        f.write(json.dumps({"ts": now, "msg": "partial"}))  # no newline
    entries = reader.read_new(hours=24)
    assert [e["entry"]["msg"] for e in entries] == ["second"]
    with open(log, "a") as f:
        f.write("\n")
    entries = reader.read_new(hours=24)
    assert [e["entry"]["msg"] for e in entries] == ["partial"]

    # Rotation: rename + recreate (new inode) restarts from 0.
    os.rename(log, log_dir / "app.log.1")
    _write_log(log, [json.dumps({"ts": now, "msg": "after rotation"})])
    entries = reader.read_new(hours=24)
    assert [e["entry"]["msg"] for e in entries] == ["after rotation"]

    # Truncation (copytruncate, same inode, size < offset) restarts.
    with open(log, "w") as f:
        f.write(json.dumps({"ts": now, "msg": "truncated"}) + "\n")
    entries = reader.read_new(hours=24)
    assert [e["entry"]["msg"] for e in entries] == ["truncated"]

    # State survives a new reader instance (process restart).
    reader2 = IncrementalLogReader(str(log_dir), str(state))
    assert reader2.read_new(hours=24) == []

    # Full read sees the window again without advancing offsets.
    full = reader2.read_full(hours=24)
    assert any("truncated" in str(e["entry"]) for e in full)
    assert reader2.read_new(hours=24) == []


def test_auto_debug_read_recent_logs_incremental(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    _write_log(
        log_dir / "x.jsonl",
        [json.dumps({"ts": time.time(), "msg": "hello"})],
    )
    monkeypatch.setenv("FB_LOG_DIR", str(log_dir))
    monkeypatch.setenv("FB_AUTO_DEBUG_STATE", str(tmp_path / "offsets.json"))
    spec = importlib.util.spec_from_file_location(
        "fangbridge_auto_debug_fase33", MCP_DIR / "fangbridge_auto_debug.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    tools = module.handle({"method": "tools/list", "id": 1})
    schema = tools["result"]["tools"][0]["inputSchema"]
    assert schema["properties"]["full"]["default"] is False
    assert len(module.read_recent_logs(24)) == 1
    assert module.read_recent_logs(24) == []  # incremental: seen once
    assert len(module.read_recent_logs(24, full=True)) == 1


# ------------------------------------------- MCP memory server end-to-end


def test_memory_server_edit_search_and_cache_restart(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    script = """
import json, sys
sys.path.insert(0, {mcp!r})
import fangbridge_memory as m
out = {{}}
out["store"] = m.store("alpha beta unique", mid="edit-me")
out["search_alpha"] = [r["id"] for r in m.search("alpha")]
m.store("epsilon zeta unique", mid="edit-me")
# Hybrid search always returns semantic neighbours; the FTS leg is
# what must forget the old text after an edit.
out["fts_alpha_after_edit"] = [r[0] for r in m.conn.execute(
    "SELECT id FROM memories_fts WHERE memories_fts MATCH 'alpha'")]
out["search_epsilon"] = [r["id"] for r in m.search("epsilon")]
out["stats"] = m.stats()
m.delete("edit-me")
out["search_epsilon_after_delete"] = [r["id"] for r in m.search("epsilon")]
print(json.dumps(out))
""".format(mcp=str(MCP_DIR))
    env = {**os.environ, "HOME": str(home)}
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True, text=True, timeout=60, env=env,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    assert out["search_alpha"] == ["edit-me"]
    assert out["fts_alpha_after_edit"] == []
    assert out["search_epsilon"] == ["edit-me"]
    assert out["search_epsilon_after_delete"] == []
    cache_stats = out["stats"]["embedder"]["persistent_cache"]
    assert cache_stats["model"] == "hash-3072-v1"
    assert cache_stats["persisted"] >= 2  # write-through, before any flush

    # Restart: cache + FTS survive in the tmp HOME database.
    db = home / ".deepseek" / "data" / "memory.db"
    conn = sqlite3.connect(db)
    assert fts_integrity_check(conn)
    models = {r[0] for r in conn.execute("SELECT DISTINCT model FROM embedding_cache")}
    assert models == {"hash-3072-v1"}
    conn.close()
    proc2 = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True, text=True, timeout=60, env=env,
    )
    assert proc2.returncode == 0, proc2.stderr[-2000:]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
