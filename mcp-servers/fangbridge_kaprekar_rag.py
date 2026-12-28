#!/usr/bin/env python3
"""FangBridge RAG simbolico Kaprekar — profilo matematica opt-in (Fase 45).

Retrieval read-only sul corpus ``~/kaprekar1`` (archivio F4.6 + docs
selezionate, manifest con hash): FTS5+simboli+stemming italiano,
citazioni e stato epistemico per ogni risultato, nessuna generazione.
Vettori/sqlite-vec non adottati: assenti/pesanti su local-host, baseline
sopra gate recall@5 (docs/65, ADR 0014).

Tool: kaprekar_rag_status, kaprekar_rag_search, kaprekar_rag_manifest.
Rollback: rimozione dal profilo matematica (docs/65).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from fangbridge.utils import kaprekar_rag  # noqa: E402


def tool_status(_args: dict) -> dict:
    return kaprekar_rag.get_rag().status()


def tool_search(args: dict) -> dict:
    try:
        return kaprekar_rag.get_rag().search(
            args.get("query", ""), limit=args.get("limit", 5),
            kind=args.get("kind"),
            epistemic_status=args.get("epistemic_status"))
    except (ValueError, TypeError) as exc:
        return {"error": "invalid_input", "detail": str(exc),
                "epistemic_status": "no_result_produced"}


def tool_manifest(_args: dict) -> dict:
    manifest = kaprekar_rag.get_rag().manifest
    return {k: manifest[k] for k in
            ("schema", "corpus_root", "available", "file_count",
             "total_bytes", "aggregate_sha256", "excluded",
             "chunk_count", "chunks_by_kind",
             "chunks_by_epistemic_status", "epistemic_rule")}


TOOLS = [
    ("kaprekar_rag_status",
     "Stato RAG Kaprekar read-only: corpus, chunk per tipo/stato "
     "epistemico, backend FTS5+simboli. Nessuna generazione.",
     {}, []),
    ("kaprekar_rag_search",
     "Cerca nel corpus Kaprekar (teoremi/definizioni/docs): query, "
     "limit 1..20, kind ed epistemic_status opzionali. Ogni risultato "
     "con citazione, source_ids risolti, status e proof_status: "
     "claimed/speculative/unclassified NON sono verificati.",
     {"query": "string", "limit": "integer", "kind": "string",
      "epistemic_status": "string"},
     ["query"]),
    ("kaprekar_rag_manifest",
     "Manifest corpus Kaprekar: file inclusi/esclusi con motivo, "
     "hash aggregato, conteggi chunk. Read-only.",
     {}, []),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    args = args or {}
    if name == "kaprekar_rag_status":
        return tool_status(args)
    if name == "kaprekar_rag_search":
        return tool_search(args)
    if name == "kaprekar_rag_manifest":
        return tool_manifest(args)
    return {"error": f"tool sconosciuto: {name}"}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-kaprekar-rag", "1.0", handler, TOOLS, timeout=30)
