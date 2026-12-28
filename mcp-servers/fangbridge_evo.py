# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Evolutions — 6 ottimizzazioni zero-RAM
1. Local Intent Router — 50 regole per query semplici
2. Context Compression — ForgettingCurve su cronologia
3. Prompt Cache L1 — Cache risposte frequenti
4. Token Budget — Tracking giornaliero + alert
5. Embedding Cache — Cache vettori Gemini
6. MCP Lazy — Caricamento on-demand
"""

import hashlib
import json
import math
import re
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from datetime import datetime
from typing import Any

# ═══════════════════════════════════════════════════
# 1. LOCAL INTENT ROUTER
# ═══════════════════════════════════════════════════


class IntentRouter:
    """Route simple queries to local rules, bypass LLM entirely."""

    def __init__(self):
        self.rules = [
            # (pattern, handler, description)
            (
                r"(che ore sono|che ora è|what time|current time)",
                self._time,
                "Ora corrente",
            ),
            (
                r"(quanta ram|free ram|memoria libera|free -h)",
                self._ram,
                "RAM disponibile",
            ),
            (
                r"(quanto disco|free disk|spazio disco|df -h)",
                self._disk,
                "Spazio disco",
            ),
            (
                r"(che giorno è|today date|data oggi|current date)",
                self._date,
                "Data corrente",
            ),
            (r"(uptime|da quanto è acceso)", self._uptime, "Uptime sistema"),
            (
                r"(stato rete|network status|rete ok|internet)",
                self._network,
                "Stato rete",
            ),
            (r"(apri file|open file|leggi file|cat )", self._file_read, "Leggi file"),
            (r"(ping|test connessione|test network)", self._ping, "Test rete"),
            (r"(processi|ps aux|lista processi)", self._processes, "Lista processi"),
            (r"(temperatura|cpu temp|quanto scalda)", self._temp, "Temperatura CPU"),
            (r"(chi sei|come ti chiami|your name)", self._identity, "Identità"),
            (r"(versione|version|what version)", self._version, "Versione sistema"),
            (r"(aiuto|help|comandi|what can you do)", self._help, "Lista comandi"),
            (r"(grazie|thank|thanks|ok|capito)", self._ack, "Acknowledgment"),
            (r"(token budget|quanti token|token usage)", self._tokens, "Token budget"),
        ]
        self.stats = {"hits": 0, "misses": 0}

    def route(self, query: str) -> dict | None:
        """Try to handle query locally. Returns None if needs LLM."""
        query_lower = query.lower().strip()

        for pattern, handler, desc in self.rules:
            if re.search(pattern, query_lower):
                result = handler()
                result["routed"] = True
                result["rule"] = desc
                self.stats["hits"] += 1
                return result

        self.stats["misses"] += 1
        return None

    def _run(self, cmd):
        try:
            return subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=5
            ).stdout.strip()[:500]
        except Exception:
            return "(unavailable)"

    def _time(self):
        return {
            "text": f"Sono le {datetime.now().strftime('%H:%M:%S')} del {datetime.now().strftime('%d/%m/%Y')}",
            "provider": "local-router",
        }

    def _ram(self):
        out = self._run(
            'free -h | grep Mem | awk \'{print $3 "/" $2 " usati, " $4 " liberi, " $7 " disponibili"}\''
        )
        return {"text": f"RAM: {out}", "provider": "local-router"}

    def _disk(self):
        out = self._run(
            'df -h / | tail -1 | awk \'{print $3 "/" $2 " usati (" $5 ")"}\''
        )
        return {"text": f"Disco: {out}", "provider": "local-router"}

    def _date(self):
        return {
            "text": f"Oggi è {datetime.now().strftime('%A %d %B %Y')}",
            "provider": "local-router",
        }

    def _uptime(self):
        out = self._run("uptime -p")
        return {"text": f"Sistema acceso: {out}", "provider": "local-router"}

    def _network(self):
        online = self._run(
            "ping -c1 -W1 1.1.1.1 >/dev/null 2>&1 && echo ONLINE || echo OFFLINE"
        )
        return {"text": f"Rete: {online}", "provider": "local-router"}

    def _file_read(self):
        return {
            "text": "Usa il tool MCP sys-core per leggere file",
            "provider": "local-router",
        }

    def _ping(self):
        out = self._run("ping -c1 -W2 1.1.1.1 2>&1 | tail -1")
        return {"text": f"Ping 1.1.1.1: {out}", "provider": "local-router"}

    def _processes(self):
        out = self._run("ps aux | wc -l")
        return {"text": f"Processi attivi: {out}", "provider": "local-router"}

    def _temp(self):
        out = self._run(
            "sensors 2>/dev/null | grep -E 'Core|temp1' | head -2 | tr '\n' ' '"
        )
        return {"text": f"Temperature: {out or 'N/A'}", "provider": "local-router"}

    def _identity(self):
        return {
            "text": "Sono FangBridge, un agente AI con memoria persistente, gateway multi-LLM, e diagnostica autonoma.",
            "provider": "local-router",
        }

    def _version(self):
        return {
            "text": "FangBridge v2.0 — Kernel: MemOS Light — LLM: DeepSeek/Gemini/OpenRouter — DB: Datastore+SQLite",
            "provider": "local-router",
        }

    def _help(self):
        cmds = [f"• {desc}" for _, _, desc in self.rules]
        return {
            "text": "Posso rispondere senza LLM a:\n" + "\n".join(cmds[:10]),
            "provider": "local-router",
        }

    def _ack(self):
        return {"text": "👍", "provider": "local-router"}

    def _tokens(self):
        return {
            "text": "Token budget: vedi `token_budget.stats()`",
            "provider": "local-router",
        }


# ═══════════════════════════════════════════════════
# 2. CONTEXT COMPRESSION
# ═══════════════════════════════════════════════════


class ContextCompressor:
    """Compress conversation history using ForgettingCurve."""

    def __init__(self, max_recent: int = 3, lambda_per_hour: float = 0.001):
        self.max_recent = max_recent
        self.lambda_per_hour = lambda_per_hour

    def compress(self, messages: list[dict]) -> str:
        """Build a compressed context string from message history."""
        if len(messages) <= self.max_recent:
            return "\n".join(m.get("content", "") for m in messages)

        recent = messages[-self.max_recent :]
        old = messages[: -self.max_recent]

        # Summarize old messages
        now = time.time()
        old_texts = []
        for m in old:
            age_hours = (now - m.get("timestamp", now)) / 3600.0
            weight = math.exp(-self.lambda_per_hour * age_hours)
            if weight > 0.1:  # Only include still-relevant messages
                content = m.get("content", "")[:200]  # Truncate
                old_texts.append(f"[{weight:.1f}] {content}")

        summary = (
            f"[Contesto precedente — {len(old_texts)} messaggi, peso medio {sum(self._weights(old)) / max(1, len(old)):.2f}]\n"
            + "\n".join(old_texts)
        )
        recent_text = "\n".join(m.get("content", "") for m in recent)

        return f"{summary}\n\n[Recenti]\n{recent_text}"

    def _weights(self, messages):
        now = time.time()
        return [
            math.exp(-self.lambda_per_hour * (now - m.get("timestamp", now)) / 3600.0)
            for m in messages
        ]


# ═══════════════════════════════════════════════════
# 3. PROMPT CACHE L1
# ═══════════════════════════════════════════════════


class PromptCache:
    """LRU cache for LLM responses. Hash-based dedup."""

    def __init__(self, max_size: int = 100, ttl: int = 1800):
        self.cache: OrderedDict[str, Any] = OrderedDict()
        self.max = max_size
        self.ttl = ttl
        self.hits = 0
        self.misses = 0
        self.lock = threading.Lock()

    def _key(self, prompt: str) -> str:
        return hashlib.md5(prompt.encode()).hexdigest()[:12]

    def get(self, prompt: str) -> dict | None:
        with self.lock:
            key = self._key(prompt)
            if key in self.cache:
                entry = self.cache[key]
                if time.time() - entry["ts"] < self.ttl:
                    self.cache.move_to_end(key)
                    self.hits += 1
                    return entry["data"]
                else:
                    del self.cache[key]
            self.misses += 1
            return None

    def set(self, prompt: str, data: dict):
        with self.lock:
            key = self._key(prompt)
            if key in self.cache:
                self.cache.move_to_end(key)
            else:
                if len(self.cache) >= self.max:
                    self.cache.popitem(last=False)
                self.cache[key] = {"data": data, "ts": time.time()}

    def stats(self):
        t = self.hits + self.misses
        return {
            "size": len(self.cache),
            "hits": self.hits,
            "misses": self.misses,
            "rate": self.hits / t if t else 0,
        }


# ═══════════════════════════════════════════════════
# 4. TOKEN BUDGET
# ═══════════════════════════════════════════════════


class TokenBudget:
    """Track daily token usage across providers."""

    def __init__(self):
        self.providers = {
            "deepseek": {"tokens": 0, "limit": 100000},
            "gemini": {"tokens": 0, "limit": 500},
            "embedding": {"tokens": 0, "limit": 1500},
        }
        self.day = datetime.now().day
        self.lock = threading.Lock()

    def _reset_if_new_day(self):
        today = datetime.now().day
        if today != self.day:
            for p in self.providers.values():
                p["tokens"] = 0
            self.day = today

    def record(self, provider: str, tokens: int):
        with self.lock:
            self._reset_if_new_day()
            if provider in self.providers:
                self.providers[provider]["tokens"] += tokens

    def stats(self) -> dict:
        with self.lock:
            self._reset_if_new_day()
            result = {}
            for name, p in self.providers.items():
                used = p["tokens"]
                limit = p["limit"]
                pct = used / limit * 100 if limit else 0
                result[name] = {
                    "used": used,
                    "limit": limit,
                    "pct": round(pct, 1),
                    "alert": pct > 80,
                }
            return result

    def can_use(self, provider: str) -> bool:
        s = self.stats()
        return s.get(provider, {}).get("pct", 0) < 100


# ═══════════════════════════════════════════════════
# 5. EMBEDDING CACHE
# ═══════════════════════════════════════════════════


class EmbeddingCache:
    """Cache Gemini embeddings to avoid re-computation."""

    def __init__(self, max_size: int = 500, ttl: int = 3600):
        self.cache: OrderedDict[str, Any] = OrderedDict()
        self.max = max_size
        self.ttl = ttl
        self.hits = 0
        self.misses = 0

    def _key(self, text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def get(self, text: str) -> list[float] | None:
        key = self._key(text)
        if key in self.cache:
            entry = self.cache[key]
            if time.time() - entry["ts"] < self.ttl:
                self.cache.move_to_end(key)
                self.hits += 1
                return entry["vec"]
            else:
                del self.cache[key]
        self.misses += 1
        return None

    def set(self, text: str, vec: list[float]):
        key = self._key(text)
        if key in self.cache:
            self.cache.move_to_end(key)
        else:
            if len(self.cache) >= self.max:
                self.cache.popitem(last=False)
            self.cache[key] = {"vec": vec, "ts": time.time()}

    def stats(self):
        t = self.hits + self.misses
        return {
            "size": len(self.cache),
            "hits": self.hits,
            "misses": self.misses,
            "rate": self.hits / t if t else 0,
        }


# ═══════════════════════════════════════════════════
# 6. MCP LAZY LOADING
# ═══════════════════════════════════════════════════


class MCPLazyLoader:
    """Track MCP usage and recommend servers to disable."""

    CORE = ["llm-gateway", "fangbridge-db", "sys-core", "fangbridge-diag"]
    OPTIONAL = ["GitHub", "stitch-governance", "google-cloud", "Engram", "OpenFang"]

    def __init__(self):
        self.access_log = {
            s: {"count": 0, "last": 0} for s in self.CORE + self.OPTIONAL
        }

    def record_access(self, server: str):
        if server in self.access_log:
            self.access_log[server]["count"] += 1
            self.access_log[server]["last"] = time.time()

    def idle_servers(self, idle_seconds: int = 3600) -> list[str]:
        """Return servers unused for > idle_seconds."""
        now = time.time()
        return [
            s for s in self.OPTIONAL if now - self.access_log[s]["last"] > idle_seconds
        ]

    def recommendation(self) -> dict:
        return {
            "core": self.CORE,
            "optional": self.OPTIONAL,
            "idle": self.idle_servers(),
            "access_counts": {s: self.access_log[s]["count"] for s in self.access_log},
        }


# ═══════════════════════════════════════════════════
# EVOLUTION HUB — Integrates all 6
# ═══════════════════════════════════════════════════


class EvolutionHub:
    """Central coordinator for all 6 evolutions."""

    def __init__(self):
        self.router = IntentRouter()
        self.compressor = ContextCompressor()
        self.prompt_cache = PromptCache()
        self.token_budget = TokenBudget()
        self.embedding_cache = EmbeddingCache()
        self.mcp_lazy = MCPLazyLoader()

    def process(
        self, query: str, history: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Full pipeline: route → cache → compress → LLM → track."""

        # Step 1: Try local routing (free)
        local = self.router.route(query)
        if local:
            return local

        # Step 2: Check prompt cache
        cached = self.prompt_cache.get(query)
        if cached:
            return {**cached, "cached": True}

        # Step 3: Compress history if needed
        if history:
            context = self.compressor.compress(history)
        else:
            context = query

        # Step 4: Build final prompt
        full_prompt = context if history else query

        # Step 5: Would call LLM here (mock for now)
        # In production: result = gateway(full_prompt)
        # self.token_budget.record("deepseek", len(full_prompt.split()))
        result = {
            "text": f"[LLM would process: {len(full_prompt.split())} tokens]",
            "provider": "hub",
            "compressed": history is not None and len(history) > 3,
        }

        # Step 6: Cache result
        self.prompt_cache.set(query, result)

        return result

    def full_stats(self) -> dict:
        return {
            "router": self.router.stats,
            "prompt_cache": self.prompt_cache.stats(),
            "token_budget": self.token_budget.stats(),
            "embedding_cache": self.embedding_cache.stats(),
            "mcp_lazy": self.mcp_lazy.recommendation(),
        }


# ═══════════════════════════════════════════════════
# MCP SERVER INTERFACE
# ═══════════════════════════════════════════════════

hub = EvolutionHub()

TOOLS = {
    "evo_router_test": lambda a: (
        hub.router.route(a.get("query", "")) or {"routed": False}
    ),
    "evo_cache_stats": lambda a: hub.prompt_cache.stats(),
    "evo_token_budget": lambda a: hub.token_budget.stats(),
    "evo_compress_context": lambda a: {
        "compressed": hub.compressor.compress(a.get("messages", []))
    },
    "evo_embedding_stats": lambda a: hub.embedding_cache.stats(),
    "evo_mcp_recommend": lambda a: hub.mcp_lazy.recommendation(),
    "evo_full_stats": lambda a: hub.full_stats(),
    "evo_process": lambda a: hub.process(a.get("query", ""), a.get("history", None)),
}


def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    rid = request.get("id", 0)

    if method == "tools/list":
        tools = [
            {
                "name": n,
                "description": f"Evolution: {n.replace('evo_', '').replace('_', ' ').title()}",
                "inputSchema": {"type": "object", "properties": {}},
            }
            for n in TOOLS
        ]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}

    elif method == "tools/call":
        params = request.get("params", {})
        tool_name = params.get("name", "")
        args = params.get("arguments", {})

        if tool_name in TOOLS:
            result = TOOLS[tool_name](args)
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = handle_request(req)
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

    run_legacy_loop(handle_request)
