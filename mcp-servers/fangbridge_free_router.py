#!/usr/bin/env python3
"""FangBridge Free Router — router MCP stdlib verso il pool gratuito.

Tools: chat / search / docs / stt / guard / health.
"""
import os
import sys
import time
import hashlib

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, ".."))
sys.path.insert(0, os.path.join(_HERE, "..", "src"))

from fang_mcp_common import serve  # noqa: E402

from fangbridge.free_pool.config import load_config  # noqa: E402
from fangbridge.free_pool.ledger import Ledger  # noqa: E402
from fangbridge.free_pool.pool import FreePool  # noqa: E402
from fangbridge.free_pool.types import ChatRequest  # noqa: E402
from fangbridge.search_stt import SearchSTT  # noqa: E402

VERSION = "1.0.0"
NAME = "fangbridge-free-router"

LEDGER_PATH = os.environ.get(
    "FANG_FREE_LEDGER",
    os.path.expanduser("~/.local/state/fangbridge/free-pool.sqlite3"),
)

_config = load_config()
_pool = None
_ledger = None
_stt = None
_cache = {}
_CACHE_TTL = 3600


def _pool_singleton():
    global _pool, _ledger
    if _pool is None:
        cfg = _config
        _ledger = Ledger(os.environ.get("FANG_FREE_LEDGER", LEDGER_PATH))
        _pool = FreePool(
            aliases=cfg.aliases, providers=cfg.providers,
            ledger=_ledger, enabled=cfg.enabled,
        )
    return _pool


def _stt_singleton():
    global _stt
    if _stt is None:
        _stt = SearchSTT()
    return _stt


def _cache_key(*parts):
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()


def _get_cache(key):
    v = _cache.get(key)
    if not v or time.time() - v[0] > _CACHE_TTL:
        return None
    return v[1]


def _put_cache(key, val):
    _cache[key] = (time.time(), val)


def _err(msg, kind="error"):
    return {"error": str(msg)[:200], "kind": kind}


def _send_prompt(prompt):
    if not isinstance(prompt, str):
        return None, _err("prompt deve essere stringa", "kind")
    if "SECRET" in prompt:
        return None, _err("richiesta rifiutata: contenuto riservato", "rejected")
    return prompt, None


def chat(alias, prompt, data_class="public", max_tokens=512):
    prompt, e = _send_prompt(prompt)
    if e:
        return e
    valid = {"public"}  # Fase82: free/trial solo PUBLIC
    if data_class not in valid:
        return _err(f"data_class in {sorted(valid)}", "kind")
    if not isinstance(max_tokens, int) or max_tokens <= 0:
        return _err("max_tokens int > 0", "kind")
    req = ChatRequest(
        alias=alias,
        messages=({"role": "user", "content": prompt},),
        data_class=data_class,
        max_tokens=max_tokens,
        purpose="chat",
    )
    try:
        r = _pool_singleton().chat(req)
    except Exception as exc:
        return _err(exc)
    return {
        "provider": r.provider,
        "model": r.model,
        "text": r.text,
        "tokens": {"in": r.tokens_in, "out": r.tokens_out},
        "latency_ms": r.latency_ms,
        "call_id": r.call_id,
    }


def search(query, max_results=5):
    query, e = _send_prompt(query)
    if e:
        return e
    if not isinstance(max_results, int) or max_results <= 0:
        return _err("max_results int > 0", "kind")
    key = _cache_key("search", query, max_results)
    hit = _get_cache(key)
    if hit is not None:
        hit = dict(hit)
        hit["hit"] = True
        return hit
    try:
        r = _stt_singleton().search(query, max_results=max_results)
    except Exception as exc:
        return _err(exc)
    out = {
        "query": r.query,
        "answer": r.answer,
        "results": list(r.results),
        "hit": False,
    }
    _put_cache(key, out)
    return out


def docs(library, query):
    query, e = _send_prompt(query)
    if e:
        return e
    key = _cache_key("docs", library, query)
    hit = _get_cache(key)
    if hit is not None:
        hit = dict(hit)
        hit["hit"] = True
        return hit
    tq = f"{library} {query} documentation"
    try:
        r = _stt_singleton().search(tq, max_results=5)
    except Exception as exc:
        return _err(exc)
    out = {
        "library": library,
        "query": query,
        "answer": r.answer,
        "results": list(r.results),
        "note": "Context7 profile: web",
        "hit": False,
    }
    _put_cache(key, out)
    return out


def stt(path, data_class="public"):
    if data_class != "public":
        return _err("solo data_class public consentito", "rejected")
    if not isinstance(path, str):
        return _err("path deve essere stringa", "kind")
    if not os.path.isfile(path):
        return _err("file inesistente", "kind")
    if os.path.getsize(path) > 25 * 1024 * 1024:
        return _err("file > 25MB", "kind")
    try:
        with open(path, "rb") as fh:
            audio = fh.read()
        r = _stt_singleton().transcribe(audio, os.path.basename(path))
    except Exception as exc:
        return _err(exc)
    return {"text": r.text}


def guard(prompt):
    prompt, e = _send_prompt(prompt)
    if e:
        return e
    req = ChatRequest(
        alias="guard",
        messages=({"role": "user", "content": prompt},),
        data_class="public",
        max_tokens=64,
        purpose="guard",
    )
    try:
        r = _pool_singleton().chat(req)
    except Exception as exc:
        return _err(exc)
    return {"text": r.text, "call_id": r.call_id}


def health():
    try:
        stats = _pool_singleton().stats()
    except Exception as exc:
        return _err(exc)
    return {"stats": stats, "aliases": list(getattr(_config, "aliases", {}))}


TOOLS = [
    {
        "name": "fang_free_chat",
        "description": "Chat via pool gratuito. alias enum, prompt, data_class public, max_tokens.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "alias": {"type": "string"},
                "prompt": {"type": "string"},
                "data_class": {"type": "string", "enum": ["public"]},
                "max_tokens": {"type": "integer"},
            },
            "required": ["alias", "prompt"],
        },
    },
    {
        "name": "fang_free_search",
        "description": "SearchSTT search con cache in-memory TTL 3600.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_results": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "fang_free_docs",
        "description": "Docs search-backed (library + query + documentation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "library": {"type": "string"},
                "query": {"type": "string"},
            },
            "required": ["library", "query"],
        },
    },
    {
        "name": "fang_free_stt",
        "description": "Transcribe audio (solo public, <=25MB).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "data_class": {"type": "string", "enum": ["public"]},
            },
            "required": ["path"],
        },
    },
    {
        "name": "fang_free_guard",
        "description": "Guard chat breve (alias guard).",
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string"}},
            "required": ["prompt"],
        },
    },
    {
        "name": "fang_free_health",
        "description": "Pool stats + alias list.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

ALIASES = {
    "chat": "fang_free_chat",
    "search": "fang_free_search",
    "docs": "fang_free_docs",
    "stt": "fang_free_stt",
    "guard": "fang_free_guard",
    "health": "fang_free_health",
}


def handler(name, args):
    return {
        "fang_free_chat": lambda: chat(
            args.get("alias", ""),
            args.get("prompt", ""),
            args.get("data_class", "public"),
            args.get("max_tokens", 512),
        ),
        "fang_free_search": lambda: search(args.get("query", ""), args.get("max_results", 5)),
        "fang_free_docs": lambda: docs(args.get("library", ""), args.get("query", "")),
        "fang_free_stt": lambda: stt(args.get("path", ""), args.get("data_class", "public")),
        "fang_free_guard": lambda: guard(args.get("prompt", "")),
        "fang_free_health": health,
    }.get(name, lambda: _err(f"tool sconosciuto: {name}", "kind"))()


if __name__ == "__main__":
    serve(NAME, VERSION, handler, TOOLS, timeout=60, aliases=ALIASES)
