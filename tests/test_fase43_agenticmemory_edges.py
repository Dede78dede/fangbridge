"""Fase 43: AgenticMemory edges SQLite read-only (ADR 0007).

Prototipo su DB temporanei: schema edges con provenance/stato
epistemico, estrazione deterministica senza LLM, retrieval FTS5+hop
vs FTS5-solo su ground truth sintetico dichiarato, drop=rollback,
CLI che rifiuta scritture sul DB live. Stdlib-only.
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp-servers"))
import fang_memory_edges as edges  # noqa: E402


def _db(tmp_path, memories):
    path = tmp_path / "memory.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE memories (id TEXT PRIMARY KEY, content TEXT,"
        " created_at REAL, deleted INTEGER DEFAULT 0)")
    conn.execute(
        "CREATE VIRTUAL TABLE memories_fts USING fts5("
        "id, content, content='memories', content_rowid='rowid')")
    for i, (mid, content) in enumerate(memories):
        conn.execute("INSERT INTO memories VALUES (?,?,?,0)",
                     (mid, content, 1700000000.0 + i))
    conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")
    conn.commit()
    return path, conn


CORPUS = [
    ("m1", "Kaprekar routine converge a 6174 per numeri di quattro cifre"),
    ("m2", "il numero 6174 e la costante di Kaprekar dimostrata"),
    ("m3", "FangBridge usa SQLite con indice FTS5 per la memoria"),
    ("m4", "la memoria di FangBridge conserva provenance e stato epistemico"),
    ("m5", "CodeWhale chiama i server MCP del profilo memoria"),
    ("m6", "ricetta ceramica con smalto crackle e cottura lenta"),
]


def test_schema_validation_and_drop_rollback(tmp_path):
    _, conn = _db(tmp_path, CORPUS)
    assert edges.stats(conn)["edges_table"] == "absent"
    assert edges.ensure_edges(conn)["created"] is True
    assert edges.ensure_edges(conn)["created"] is False  # idempotente
    cols = [r[1] for r in conn.execute("PRAGMA table_info(edges)")]
    for col in ("subject", "predicate", "object", "ts",
                "provenance", "epistemic_status"):
        assert col in cols
    assert edges.add_edge(conn, "entity:a", "relates_to", "entity:b",
                          "manual:test", "demonstrated", ts=1.0)
    assert not edges.add_edge(conn, "entity:a", "relates_to", "entity:b",
                              "manual:test", "demonstrated", ts=2.0)
    with pytest.raises(ValueError):
        edges.add_edge(conn, "entity:a", "x", "entity:b", "p", "certo")
    with pytest.raises(ValueError):
        edges.add_edge(conn, "", "x", "entity:b", "p", "derived")
    assert edges.drop_edges(conn)["dropped_edges"] == 1
    assert edges.stats(conn)["edges_table"] == "absent"
    conn.close()


def test_extract_entities_deterministic_no_llm():
    text = "FangBridge e CodeWhale usano SQLite FTS5 e fang_memory_index"
    got = edges.extract_entities(text)
    assert got == edges.extract_entities(text)
    for name in ("fangbridge", "codewhale", "sqlite", "fts5",
                 "fang-memory-index"):
        assert name in got
    assert edges.extract_entities("") == []
    assert edges.normalize_entity("JamJet Engram") == "jamjet-engram"


def test_build_mentions_provenance_and_neighbors(tmp_path):
    _, conn = _db(tmp_path, CORPUS)
    out = edges.build_mentions(conn)
    assert out["memories_scanned"] == len(CORPUS)
    assert out["mention_edges_added"] > 0
    row = conn.execute(
        "SELECT provenance, epistemic_status FROM edges"
        " WHERE subject='memory:m3' AND object='entity:fangbridge'"
    ).fetchone()
    assert row == ("extract:mentions:v1:memory:m3", "derived")
    nb1 = {n["node"] for n in edges.neighbors(conn, "memory:m3", hops=1)}
    assert "entity:fangbridge" in nb1 and "entity:sqlite" in nb1
    nb2 = {n["node"]: n for n in edges.neighbors(conn, "memory:m3", hops=2)}
    assert nb2["memory:m4"]["hop"] == 2  # via entity:fangbridge/memoria
    with pytest.raises(ValueError):
        edges.neighbors(conn, "memory:m3", hops=3)
    # rebuild idempotente: nessun duplicato
    assert edges.build_mentions(conn)["mention_edges_added"] == 0
    conn.close()


def test_expanded_recalls_what_fts_misses_synthetic_ground_truth(tmp_path):
    """Ground truth sintetico dichiarato: query senza il termine-ponte.

    'provenance epistemico' colpisce FTS solo m4; m3 (SQLite/FTS5)
    non contiene quei termini ma e' a 2 hop via entity:fangbridge.
    """
    _, conn = _db(tmp_path, CORPUS)
    edges.build_mentions(conn)
    fts_ids = [r["id"] for r in edges.fts_search(conn, "provenance epistemico")]
    assert fts_ids == ["m4"]
    exp = edges.search_expanded(conn, "provenance epistemico", k=5)
    exp_ids = [r["id"] for r in exp]
    assert "m3" in exp_ids and exp_ids[0] == "m4"
    m3 = next(r for r in exp if r["id"] == "m3")
    assert m3["sources"] == ["edges"] and m3["hop"] == 2
    conn.close()


def test_without_edges_degrades_to_fts_honestly(tmp_path):
    _, conn = _db(tmp_path, CORPUS)
    exp = edges.search_expanded(conn, "Kaprekar 6174", k=5)
    assert exp and all(r["sources"] == ["fts"] for r in exp)
    assert edges.neighbors(conn, "memory:m1") == []
    conn.close()


def test_bench_known_item_structure(tmp_path):
    big = [(f"{mid}-{i}", content + f" variante numero {i} del corpus")
           for i in range(3) for mid, content in CORPUS]
    _, conn = _db(tmp_path, big)
    edges.build_mentions(conn)
    out = edges.bench_known_item(conn, sample=10)
    assert out["method"] == "known-item masked-entity"
    for label in ("fts", "expanded"):
        assert 0.0 <= out[label]["recall@5"] <= 1.0
        assert out[label]["median_ms"] is not None
    conn.close()


def test_cli_refuses_live_write_and_mcp_readonly(tmp_path):
    path, conn = _db(tmp_path, CORPUS)
    conn.close()
    cli = [sys.executable, str(ROOT / "mcp-servers" / "fang_memory_edges.py")]
    live = pathlib.Path.home() / ".deepseek" / "data" / "memory.db"
    r = subprocess.run(cli + ["--db", str(live), "build"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 2 and "rifiutato" in r.stdout
    r = subprocess.run(cli + ["--db", str(path), "build"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and json.loads(r.stdout)["edges_total"] > 0
    # MCP stdio read-only: stats + search, DB senza scritture
    req = "\n".join(json.dumps(x) for x in [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "memory_search_expanded",
                    "arguments": {"query": "provenance epistemico", "k": 5}}},
    ]) + "\n"
    import os
    env = {**os.environ, "FB_MEMORY_EDGES_DB": str(path)}
    r = subprocess.run(
        [sys.executable, str(ROOT / "mcp-servers" / "fangbridge_memory_edges.py")],
        input=req, capture_output=True, text=True, timeout=30, env=env)
    assert "edges_stats" in r.stdout
    assert "m3" in r.stdout  # espansione presente via MCP


def test_catalog_experimental_not_in_memoria_profile():
    # Fase148 hermetic: locale reale se presente, altrimenti fixture
    # sanitizzata config/examples (status/enabled/disabled).
    sys.path.insert(0, str(ROOT / "src"))
    from fangbridge.cohesion_check import resolve_mcp_file, resolve_profiles_dir
    catalog_path, source = resolve_mcp_file(ROOT, "mcp-catalog.json")
    catalog = json.loads(catalog_path.read_text())["servers"]
    entry = catalog["fangbridge-memory-edges"]
    assert entry["_status"] == "experimental"
    assert entry["disabled"] is True and entry["enabled"] is False
    if source == "local":
        assert "Fase43" in entry["_note"]
    profiles_dir, _ = resolve_profiles_dir(ROOT)
    profile = json.loads(
        (profiles_dir / "memoria.json").read_text())["servers"]
    assert "fangbridge-memory-edges" not in profile  # gate non superato
    assert len(profile) == 7
