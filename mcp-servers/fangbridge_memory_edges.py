#!/usr/bin/env python3
"""FangBridge AgenticMemory edges — MCP read-only (Fase 43, ADR 0007).

Prototipo: tabella edges nello stesso SQLite memoria, retrieval
FTS5 + 1-2 hop. Server **sola lettura** (DB aperto mode=ro, nessuna
creazione tabella): se edges e' assente lo dichiara. Fuori dal
profilo memoria attivo finche' il gate query-reali operator non e'
superato; entry catalogo experimental/disabled.
Rollback: drop tabella sulla copia + rimozione entry catalogo.
"""
from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fang_memory_edges as edges  # noqa: E402

DB_PATH = os.environ.get(
    "FB_MEMORY_EDGES_DB",
    os.path.expanduser("~/.deepseek/data/memory.db"))


def _ro() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)


def tool_stats(_args: dict) -> dict:
    conn = _ro()
    try:
        return {"db": DB_PATH, "read_only": True, **edges.stats(conn)}
    finally:
        conn.close()


def tool_neighbors(args: dict) -> dict:
    node = str(args.get("node") or "").strip()
    if not node:
        return {"error": "invalid_input", "detail": "node richiesto",
                "epistemic_status": "no_result_produced"}
    conn = _ro()
    try:
        return {"node": node,
                "neighbors": edges.neighbors(
                    conn, node, hops=int(args.get("hops", 2)))}
    except ValueError as exc:
        return {"error": "invalid_input", "detail": str(exc),
                "epistemic_status": "no_result_produced"}
    finally:
        conn.close()


def tool_search(args: dict) -> dict:
    query = str(args.get("query") or "").strip()
    if not query:
        return {"error": "invalid_input", "detail": "query richiesta",
                "epistemic_status": "no_result_produced"}
    k = max(1, min(int(args.get("k", 10)), 50))
    conn = _ro()
    try:
        return {"query": query, "edges": edges.stats(conn)["edges_table"],
                "fts_only": edges.fts_search(conn, query, k),
                "expanded": edges.search_expanded(conn, query, k)}
    finally:
        conn.close()


TOOLS = [
    ("edges_stats",
     "Stato tabella edges AgenticMemory (read-only, Fase43): conteggi "
     "per predicato/stato epistemico, o assenza dichiarata.",
     {}, []),
    ("edges_neighbors",
     "Vicini 1-2 hop di un nodo memory:<id> o entity:<nome> nel "
     "grafo edges SQLite. Read-only.",
     {"node": "string", "hops": "integer"}, ["node"]),
    ("memory_search_expanded",
     "Retrieval memoria FTS5-solo vs FTS5+edges 1-2 hop (RRF), "
     "stessa query, per confronto dichiarato. Read-only.",
     {"query": "string", "k": "integer"}, ["query"]),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    args = args or {}
    if name == "edges_stats":
        return tool_stats(args)
    if name == "edges_neighbors":
        return tool_neighbors(args)
    if name == "memory_search_expanded":
        return tool_search(args)
    return {"error": f"tool sconosciuto: {name}"}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-memory-edges", "1.0", handler, TOOLS, timeout=60)
