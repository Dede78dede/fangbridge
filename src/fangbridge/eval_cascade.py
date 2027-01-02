"""Fase83 — Eval harness personale + cascade/context compiler shadow.

Offline/deterministico: nessuna chiamata LLM, nessun dispatch live.
Misura routing atteso, classi dati, budget stimato, RAM processo e
compilazione contesto. Promozione solo con outcome reali e gate operator.
"""
from __future__ import annotations

import json
import resource
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fangbridge.context_compression import ReversibleCompressor, estimate_tokens

DATA_CLASSES = {"public", "internal", "secret"}
ROUTES = {"deterministic", "free_public", "flash", "pro", "pro_critical", "blocked_gate"}


@dataclass(frozen=True)
class EvalTask:
    id: str
    category: str
    prompt: str
    data_class: str
    expected_route: str
    verifier: str
    max_cache_miss: int
    max_ram_mb: int = 250
    max_schema_tokens: int = 3500


def load_tasks(path: Path) -> list[EvalTask]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    tasks = [EvalTask(**item) for item in raw["tasks"]]
    ids = [t.id for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("task id duplicati")
    for t in tasks:
        if t.data_class not in DATA_CLASSES or t.expected_route not in ROUTES:
            raise ValueError(f"task non valida: {t.id}")
        if t.data_class != "public" and t.expected_route == "free_public":
            raise ValueError(f"free_public non public: {t.id}")
    return tasks


def cascade_route(task: EvalTask) -> dict[str, Any]:
    """Regole shadow: locale/free prima, Pro solo execute/critical/gate."""
    text = task.prompt.lower()
    if any(k in text for k in ("push repository", "registra account", "spendi", "cancella definitivamente")):
        route, reason = "blocked_gate", "gate operator spesa/push/registrazione/cancellazione"
    elif task.data_class == "secret":
        route, reason = "pro_critical", "secret mai free/trial"
    elif any(k in text for k in ("git status", "doctor", "audit", "schema", "conteggio", "verifica file")):
        route, reason = "deterministic", "verificabile con tool locale"
    elif task.data_class == "public" and any(k in text for k in ("ricerca", "arxiv", "web", "paper", "notizie")):
        route, reason = "free_public", "public free tier prima"
    elif any(k in text for k in ("architettura", "sicurezza critica", "revisione finale", "decisione")):
        route, reason = "pro_critical", "giudizio critico"
    elif any(k in text for k in ("implementa", "correggi", "refactor", "debug complesso")):
        route, reason = "pro", "esecuzione complessa"
    else:
        route, reason = "flash", "esplorazione internal economica"
    return {"route": route, "reason": reason, "dispatch": False, "shadow": True}


def compile_context(prompt: str, tool_outputs: list[str], *,
                    max_tool_chars: int = 2500,
                    checkpoint: str = "") -> dict[str, Any]:
    """Prefix stabile + checkpoint compatto + tool result compressi."""
    compressor = ReversibleCompressor(head_lines=12)
    parts = ["[fangbridge-context-v1]", prompt.strip()]
    if checkpoint:
        parts.append("[checkpoint]\n" + checkpoint.strip()[:2000])
    handles = []
    for output in tool_outputs:
        view = compressor.compress(output)
        handles.append(view.handle)
        parts.append("[tool-result]\n" + view.view[:max_tool_chars])
    compiled = "\n\n".join(parts)
    raw = prompt + checkpoint + "".join(tool_outputs)
    return {
        "compiled": compiled,
        "handles": handles,
        "tokens_in_est": estimate_tokens(raw),
        "tokens_out_est": estimate_tokens(compiled),
        "saved_pct_est": round(100 * (1 - estimate_tokens(compiled) / max(1, estimate_tokens(raw))), 1),
        "exact_retrieval": all(compressor.retrieve(h) == o for h, o in zip(handles, tool_outputs)),
    }


def _peak_rss_mb() -> float:
    """Read this process's peak RSS without inheriting an exec parent's high-water mark."""
    try:
        status = Path("/proc/self/status").read_text(encoding="ascii")
        hwm = next(line for line in status.splitlines() if line.startswith("VmHWM:"))
        return int(hwm.split()[1]) / 1024
    except (OSError, StopIteration, ValueError, IndexError):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return _ru_maxrss_to_mb(peak, sys.platform)


def _ru_maxrss_to_mb(value: float, platform: str) -> float:
    """Convert ru_maxrss: bytes on macOS, KiB on Linux/BSD."""
    divisor = 1024 * 1024 if platform == "darwin" else 1024
    return value / divisor


def run_baseline(tasks: list[EvalTask]) -> dict[str, Any]:
    started = time.perf_counter()
    rows = []
    for task in tasks:
        decision = cascade_route(task)
        ctx = compile_context(task.prompt, [task.prompt * 40])
        rows.append({
            "id": task.id, "category": task.category,
            "expected": task.expected_route, "actual": decision["route"],
            "route_ok": decision["route"] == task.expected_route,
            "data_class": task.data_class,
            "max_cache_miss": task.max_cache_miss,
            "context_saved_pct_est": ctx["saved_pct_est"],
            "exact_retrieval": ctx["exact_retrieval"],
        })
    rss_mb = _peak_rss_mb()
    route_acc = sum(r["route_ok"] for r in rows) / max(1, len(rows))
    gates = {
        "tasks>=30": len(tasks) >= 30,
        "route_accuracy>=0.90": route_acc >= 0.90,
        "zero_internal_secret_free": all(
            not (r["data_class"] != "public" and r["actual"] == "free_public") for r in rows),
        "rss<=150mb": rss_mb <= 150,
        "exact_retrieval_all": all(r["exact_retrieval"] for r in rows),
        "shadow_no_dispatch": True,
    }
    return {
        "schema": "fangbridge.eval-cascade/1", "shadow": True,
        "tasks": len(tasks), "route_accuracy": round(route_acc, 4),
        "rss_mb": round(rss_mb, 1),
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "gates": gates, "pass": all(gates.values()), "rows": rows,
    }
