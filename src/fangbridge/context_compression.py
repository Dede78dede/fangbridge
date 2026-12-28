"""Fase72 — Compressione reversibile interna offline (stdlib).

Vista compressa deterministica (dedup righe, head, righe critiche
FATAL/ERROR/Traceback sempre presenti, redazione Fase71) + cache in
memoria hash->originale per retrieval byte-exact. La cache NON persiste
su disco: nessun originale (potenzialmente INTERNAL/SECRET) viene scritto.
Cache limitata LRU per numero voci e byte; eviction = KeyError tipizzato.

Adapter headroom esterno: BLOCKED_NOT_ENABLED finche' operator non
autorizza wheel pinnata + hash (env FANGBRIDGE_EVAL_ALLOW_EXTERNAL=1 e
FANGBRIDGE_HEADROOM_PINNED_SHA256 registrato). Proxy/wrap esclusi sempre
(instradano traffico provider, possono detenere token OAuth): solo
eventuale libreria compress() in-process, env offline forzata.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from fangbridge.transcript_recall import redact

_CRITICAL = ("FATAL", "ERROR", "Traceback", "CRITICAL", "panic:")


def estimate_tokens(text: str) -> int:
    """Stima dichiarata chars/4 (non tokenizer reale)."""
    return max(1, round(len(text) / 4))


@dataclass(frozen=True)
class CompressedView:
    view: str
    handle: str
    chars_in: int
    tokens_in_est: int
    tokens_out_est: int
    saved_pct_est: float
    lines_in: int
    lines_shown: int


class ReversibleCompressor:
    def __init__(self, max_entries: int = 64,
                 max_bytes: int = 8 * 1024 * 1024,
                 head_lines: int = 20) -> None:
        self.max_entries = max(1, max_entries)
        self.max_bytes = max(1024, max_bytes)
        self.head_lines = max(1, head_lines)
        self._cache: OrderedDict[str, str] = OrderedDict()
        self._bytes = 0

    def compress(self, text: str) -> CompressedView:
        handle = hashlib.sha256(text.encode("utf-8")).hexdigest()
        self._store(handle, text)
        lines = text.splitlines() or [text]
        seen: list[str] = []
        seen_set: set[str] = set()
        for line in lines:
            if line not in seen_set:
                seen_set.add(line)
                seen.append(line)
        shown = [line[:200] for line in seen[:self.head_lines]]
        for line in seen:
            for marker in _CRITICAL:
                if marker in line and not any(marker in s for s in shown):
                    pos = line.index(marker)
                    shown.append(line[max(0, pos - 60):pos + 240])
        clean_shown = [redact(line)[0] for line in shown]
        view = "\n".join(clean_shown + [
            f"[ccr:{handle} lines={len(lines)} unique={len(seen)} "
            "retrieve-for-exact]"])
        tok_in, tok_out = estimate_tokens(text), estimate_tokens(view)
        return CompressedView(
            view=view, handle=handle, chars_in=len(text),
            tokens_in_est=tok_in, tokens_out_est=tok_out,
            saved_pct_est=round(100 * (1 - tok_out / tok_in), 1),
            lines_in=len(lines), lines_shown=len(clean_shown))

    def retrieve(self, handle: str) -> str:
        """Originale byte-exact; KeyError se evicted/mai visto."""
        if handle not in self._cache:
            raise KeyError(f"handle sconosciuto o evicted: {handle[:12]}")
        self._cache.move_to_end(handle)
        return self._cache[handle]

    def _store(self, handle: str, text: str) -> None:
        if handle in self._cache:
            self._cache.move_to_end(handle)
            return
        size = len(text.encode("utf-8"))
        if size > self.max_bytes:
            return  # vista prodotta, retrieval non garantito: dichiarato
        while self._cache and (len(self._cache) >= self.max_entries
                               or self._bytes + size > self.max_bytes):
            _, evicted = self._cache.popitem(last=False)
            self._bytes -= len(evicted.encode("utf-8"))
        self._cache[handle] = text
        self._bytes += size

    def stats(self) -> dict[str, Any]:
        return {"entries": len(self._cache), "bytes": self._bytes,
                "max_entries": self.max_entries,
                "max_bytes": self.max_bytes, "persistent": False}


def synthetic_tool_outputs(seed: int = 72) -> dict[str, str]:
    rng = random.Random(seed)
    rows = [{"id": i, "status": "ok" if i != 67 else "FATAL",
             "service": "synth-api", "latency_ms": 10 + (i % 7),
             "msg": "request completed synthetic"} for i in range(200)]
    logs = "\n".join(
        f"2026-01-01T00:{i % 60:02d}:00 INFO synth worker heartbeat ok"
        for i in range(300))
    logs += "\n2026-01-01T01:00:00 FATAL synth disk quota exceeded shard=7"
    code = "\n".join(f"def synth_fn_{i}(x):\n    return x + {i}  # synthetic"
                     for i in range(80))
    return {"json_array": json.dumps(rows), "log_dump": logs,
            "code_dump": code,
            "prose": " ".join(rng.choice(
                ["context", "compression", "reversible", "exact"])
                for _ in range(400))}


def evaluate() -> dict[str, Any]:
    rows: dict[str, Any] = {}
    for name, text in synthetic_tool_outputs().items():
        comp = ReversibleCompressor()
        t0 = time.perf_counter()
        result = comp.compress(text)
        exact = comp.retrieve(result.handle) == text
        rows[name] = {
            "chars_in": result.chars_in,
            "tok_in_est": result.tokens_in_est,
            "tok_out_est": result.tokens_out_est,
            "saved_pct_est": result.saved_pct_est,
            "exact_retrieval": exact,
            "fatal_preserved": ("FATAL" in result.view)
            if "FATAL" in text else None,
            "ms": round((time.perf_counter() - t0) * 1000, 3)}
    return {"internal_reversible": rows,
            "headroom": {"status": HeadroomAdapter().status,
                         "note": "real headroom NOT measured until operator "
                                 "authorizes pinned wheel + hash, offline "
                                 "env, no proxy/wrap, RAM on target hw"},
            "scope": "synthetic only, offline, in-memory cache, no live wiring"}


class HeadroomAdapter:
    """headroom esterno, bloccato di default (gate wheel/hash operator)."""

    _OFFLINE_ENV = {"HEADROOM_OFFLINE": "1", "HEADROOM_BEACON": "off",
                    "HEADROOM_TELEMETRY": "off", "DO_NOT_TRACK": "1",
                    "HEADROOM_UPDATE_CHECK": "off", "HF_HUB_OFFLINE": "1"}

    def __init__(self) -> None:
        self._fn: Any = None

    @property
    def status(self) -> str:
        if os.environ.get("FANGBRIDGE_EVAL_ALLOW_EXTERNAL") != "1":
            return "BLOCKED_NOT_ENABLED"
        if not os.environ.get("FANGBRIDGE_HEADROOM_PINNED_SHA256"):
            return "BLOCKED_NOT_ENABLED"
        try:
            for key, value in self._OFFLINE_ENV.items():
                os.environ.setdefault(key, value)
            from headroom import compress  # type: ignore[import-not-found]
            self._fn = compress
            return "READY"
        except Exception as exc:  # import assente = blocco onesto
            return f"BLOCKED_NOT_INSTALLED:{type(exc).__name__}"

    def compress(self, text: str) -> dict[str, Any]:
        if self.status != "READY":
            return {"status": self.status}
        result = self._fn([{"role": "tool", "content": text}],
                          model="gpt-4o")
        return {"status": "OK", "messages": result.messages,
                "tokens_saved": getattr(result, "tokens_saved", None),
                "ratio": getattr(result, "compression_ratio", None)}
