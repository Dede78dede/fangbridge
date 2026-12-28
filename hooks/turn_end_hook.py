#!/usr/bin/env python3
"""FangBridge turn_end — telemetria + P3: consolidamento tiered + RAG preload.

P3 (dalla FangBridge-MetaRouter-Analysis):
  1. Consolidamento post-turn: promuove l0_raw → l1_atomic (euristico, 0€).
  2. RAG preload: prepara il contesto RAG per il prossimo turno.

Observer: stdout ignorato, exit 0 sempre (fail-open). Niente LLM, niente rete.
Fase 37: telemetria via facciata fang_log (campi fissi + sanitizzazione);
mai prompt/contenuti nel log, solo conteggi e metadati.
"""
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
try:
    from fangbridge.utils import fang_log
except Exception:  # noqa: BLE001 - telemetria fail-open senza facciata
    fang_log = None  # type: ignore[assignment]

LOG = os.path.expanduser("~/.deepseek/logs/turn_usage.jsonl")
TIERED = os.path.expanduser("~/.deepseek/data/tiered_memory.db")
PRECOMPUTED = os.path.expanduser("~/.deepseek/data/fangbridge_precomputed.json")
RAG_PRELOAD = os.path.expanduser("~/.deepseek/data/rag_preload.json")
RAG_SERVER = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_rag.py")
MAX_PROMOTE = 5          # max fatti promossi per turno (DB snello)
FACT_MAX = 140           # lunghezza massima del fatto atomico

CATS = [
    ("security", ["key", "token", "password", "secret", "vulnerab", "sicur"]),
    ("code",     ["code", "bug", "fix", "refactor", "python", "gateway", "server"]),
    ("system",   ["ram", "cpu", "disco", "system", "processo", "service", "memoria"]),
    ("web",      ["web", "search", "chrome", "browser", "notizie", "arxiv"]),
    ("memory",   ["ricorda", "memoria", "remember", "promemoria"]),
]


def _classify(text: str) -> str:
    t = text.lower()
    for cat, kws in CATS:
        if any(k in t for k in kws):
            return cat
    return "other"


def _telemetry(payload: dict[str, Any]) -> None:
    usage = payload.get("usage") or {}
    fields: dict[str, Any] = {
        "model": payload.get("model") or payload.get("model_name", ""),
        "mode": payload.get("mode", ""),
        "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens", 0)),
        "output_tokens": usage.get("output_tokens", usage.get("completion_tokens", 0)),
        "cache_hit": usage.get("cache_hit_tokens", usage.get("prompt_cache_hit_tokens", None)),
        "cost_usd": payload.get("cost", payload.get("total_cost", 0)),
        "duration_ms": payload.get("duration_ms", payload.get("elapsed_ms", 0)),
        "tool_calls": payload.get("tool_count", payload.get("tool_calls", 0)),
    }
    try:
        if fang_log is not None:
            record = fang_log.build_record(
                "INFO", "turn_end", "turn-end-hook",
                session=str(payload.get("session_id") or payload.get("session") or ""),
                fields=fields)
            fang_log.emit(record, path=LOG, force=True)
        else:
            entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                     "event": "turn_end", **fields}
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 - observer fail-open dichiarato
        pass


def _consolidate() -> int:
    """P3.1 — promuove l0_raw non ancora referenziato in fatti atomici l1."""
    try:
        if not os.path.exists(TIERED):
            return 0  # never create personal DB from a hook
        c = sqlite3.connect(TIERED, timeout=2)
        c.execute("PRAGMA busy_timeout=2000")
        rows = c.execute(
            "SELECT id, content FROM l0_raw "
            "WHERE id NOT IN (SELECT COALESCE(l0_ref, -1) FROM l1_atomic) "
            "ORDER BY id DESC LIMIT 20"
        ).fetchall()
        existing = {r[0] for r in c.execute(
            "SELECT fact FROM l1_atomic ORDER BY id DESC LIMIT 500")}
        promoted = 0
        for lid, content in reversed(rows):
            if not content or promoted >= MAX_PROMOTE:
                continue
            text = str(content).strip().replace("\n", " ")[:FACT_MAX]
            if not text or text in existing:
                continue
            cat = _classify(text)
            c.execute(
                "INSERT INTO l1_atomic (l0_ref, fact, category, confidence, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (lid, text, cat, 0.3, time.strftime("%Y-%m-%dT%H:%M:%S")),
            )
            existing.add(text)
            promoted += 1
        c.commit()
        c.close()
        return promoted
    except Exception:
        return 0


def _rag_preload() -> None:
    """P3.2 — contesto RAG per il prossimo turno, fuori dal percorso caldo."""
    try:
        with open(PRECOMPUTED) as f:
            pre = json.load(f)
        intents = pre.get("intents") or []
        if not intents or time.time() - pre.get("ts", 0) > 600:
            return
        question = " ".join(intents[:3])
        payload = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "rag_query",
                       "arguments": {"question": question,
                                     "collection": "fangbridge", "k": 2}},
        }) + "\n"
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_proc import run_bounded
        bounded = run_bounded([sys.executable, RAG_SERVER], input_text=payload,
                              timeout=8, output_cap=262_144)
        r = type("R", (), {"stdout": bounded["stdout"]})()
        results: list[Any] = []
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    results = data.get("results", [])
            except Exception:
                pass
        if not results:
            return
        from fangbridge.hook_runtime import atomic_write_json
        atomic_write_json(RAG_PRELOAD,
            {"ts": time.time(), "intents": intents,
             "results": [{"source": x.get("source", ""),
                          "text": str(x.get("text", ""))[:160]}
                         for x in results[:2] if isinstance(x, dict)]})
    except Exception:
        pass


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)

    deadline = time.monotonic() + 10.0
    _telemetry(payload)
    if time.monotonic() < deadline:
        _consolidate()
    if time.monotonic() < deadline:
        _rag_preload()
    sys.exit(0)


if __name__ == "__main__":
    main()
