"""Fase 41 — export JSONL verso schema OpenTelemetry GenAI (stdlib-only).

Mapping stabile e *allowlist-only* delle metriche JSONL esistenti
(gateway/router, turn usage, routing, chiamate MCP, proposte
proattive, audit negazioni) verso record span in stile OTel GenAI
semantic conventions (``gen_ai.operation.name``, ``gen_ai.provider.name``,
``gen_ai.request.model``, ``gen_ai.usage.input_tokens`` /
``output_tokens``, ``gen_ai.tool.name``, ``gen_ai.agent.name``,
``gen_ai.conversation.id``, ``error.type``). Gli attributi senza
equivalente GenAI restano nel namespace ``fangbridge.*`` dichiarato.

Regole non negoziabili (gate roadmap 51, test canarino):

- **Export off di default**: ``export()`` scrive solo con
  ``enabled=True`` esplicito oppure env ``FANG_OTEL_GENAI_EXPORT``
  in {1,true,yes,on}. Nessun demone, nessuna rete, nessuna
  piattaforma: un file JSONL locale 0600 scelto dal chiamante.
- **Zero contenuti**: il mapping copia solo campi in allowlist per
  sorgente; prompt, messaggi, argomenti tool, testi di errore,
  ``features`` di routing e qualunque campo non elencato vengono
  *scartati*, non redatti-e-inclusi. Le stringhe ammesse sono
  identificatori: passano da slug + scrub segreti di ``fang_log``
  (Fase 37). Gli id di sessione/conversazione sono hash SHA-256
  troncati, mai il valore originale.
- **Niente dipendenze nuove**: niente SDK opentelemetry; il formato
  e' JSONL documentato (schema ``fangbridge.otel-genai/1``),
  importabile in futuro da un collector senza riscrivere le sorgenti.
- **Deterministico**: trace/span id derivati da hash di
  (sorgente, ts, nome, ordinale); riesportare le stesse righe
  produce gli stessi id. Timestamp naive interpretati come ora
  locale di sistema (cosi' li scrivono le sorgenti esistenti).

Rollback: rimuovere questo modulo + ``scripts/fang-otel-export``;
nessuna sorgente esistente viene modificata.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from fangbridge.utils import fang_log

SCHEMA = "fangbridge.otel-genai/1"
ENV_FLAG = "FANG_OTEL_GENAI_EXPORT"
_TRUTHY = frozenset({"1", "true", "yes", "on"})
_SLUG_RE = re.compile(r"[^a-z0-9_.\-/]+")
MAX_SERVERS = 20


def export_enabled(env: dict[str, str] | None = None) -> bool:
    """True solo se l'export e' stato acceso esplicitamente via env."""
    value = (env if env is not None else os.environ).get(ENV_FLAG, "")
    return value.strip().lower() in _TRUTHY


def _slug(value: object, fallback: str = "", max_len: int = 96) -> str:
    text = fang_log.scrub_text(str(value or "")).strip().lower()
    text = _SLUG_RE.sub("_", text).strip("_.-/")[:max_len].strip("_.-/")
    return text or fallback


def _num(value: object) -> float | int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _int(value: object) -> int | None:
    num = _num(value)
    return int(num) if num is not None else None


def _hash_id(value: object) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def _parse_ts(value: object) -> int | None:
    """Epoch nanosecondi da ts ISO (naive = ora locale) o numerico."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value * 1_000_000_000)
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.astimezone()  # sorgenti esistenti: ora locale
    return int(moment.timestamp() * 1_000_000_000)


def _span(source: str, ordinal: int, ts_raw: object, operation: str,
          name_suffix: str, duration_ms: object, ok: bool | None,
          attributes: dict[str, Any]) -> dict[str, Any] | None:
    start = _parse_ts(ts_raw)
    if start is None:
        return None
    duration = _num(duration_ms)
    end = start + int(duration * 1_000_000) if duration and duration > 0 else start
    name = f"{operation} {name_suffix}".strip()
    seed = f"{source}\0{ts_raw}\0{name}\0{ordinal}".encode("utf-8")
    digest = hashlib.sha256(seed).hexdigest()
    attrs = {"gen_ai.operation.name": operation}
    attrs.update({k: v for k, v in attributes.items() if v is not None})
    return {
        "schema": SCHEMA,
        "resource": {"service.name": "fangbridge"},
        "scope": {"name": "fangbridge.otel_genai", "version": "1"},
        "trace_id": digest[:32],
        "span_id": digest[32:48],
        "name": name,
        "kind": "internal",
        "start_time_unix_nano": start,
        "end_time_unix_nano": end,
        "attributes": attrs,
        "status": {"code": "unset" if ok is None else ("ok" if ok else "error")},
        "events": [],  # mai eventi di contenuto (prompt/completion)
        "fangbridge.source": source,
    }


# --- Mapper per sorgente: SOLO campi elencati, tutto il resto scartato ---

def _map_gateway(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    tool = _slug(row.get("tool"), "tool")
    ok = row.get("ok") if isinstance(row.get("ok"), bool) else None
    return _span("gateway-router-metrics", ordinal, row.get("ts"),
                 "execute_tool", tool, row.get("latency_ms"), ok, {
                     "gen_ai.tool.name": tool,
                     "gen_ai.provider.name": _slug(row.get("provider")) or None,
                     "gen_ai.request.model": _slug(row.get("model")) or None,
                     "fangbridge.server": _slug(row.get("server")) or None,
                     "fangbridge.usage.total_tokens": _int(row.get("tokens")),
                     "fangbridge.cost": _num(row.get("cost")),
                     "error.type": "tool_error" if ok is False else None,
                 })


def _map_turn_usage(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    event = _slug(row.get("event"), "turn")
    operation = "invoke_agent" if event == "subagent_spawn" else "chat"
    model = _slug(row.get("model")) or None
    raw_usage = row.get("usage")
    usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
    return _span("turn_usage", ordinal, row.get("ts"), operation,
                 model or event, row.get("duration_ms"), True, {
                     "gen_ai.request.model": model,
                     "gen_ai.agent.name": _slug(row.get("agent")) or None,
                     "gen_ai.usage.input_tokens": _int(
                         row.get("input_tokens", usage.get("input_tokens"))),
                     "gen_ai.usage.output_tokens": _int(
                         row.get("output_tokens", usage.get("output_tokens"))),
                     "fangbridge.turn.event": event,
                     "fangbridge.turn.mode": _slug(row.get("mode")) or None,
                     "fangbridge.cache_hit": _int(row.get("cache_hit")),
                     "fangbridge.cost_usd": _num(row.get("cost_usd")),
                     "fangbridge.tool_calls": _int(row.get("tool_calls")),
                 })


def _map_routing(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    # ``features`` scartato interamente: puo' derivare dal prompt.
    ok = row.get("success") if isinstance(row.get("success"), bool) else None
    provider = _slug(row.get("provider")) or None
    return _span("routing_decisions", ordinal, row.get("ts"), "chat",
                 provider or "routing", row.get("latency_ms"), ok, {
                     "gen_ai.provider.name": provider,
                     "fangbridge.routing.method": _slug(row.get("method")) or None,
                     "fangbridge.prompt.length_chars": _int(row.get("prompt_len")),
                     "error.type": "routing_error" if ok is False else None,
                 })


def _map_mcp_calls(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    # Testo ``error`` scartato: resta solo error.type tipizzato.
    tool = _slug(row.get("tool"), "tool")
    ok = row.get("success") if isinstance(row.get("success"), bool) else None
    has_error = bool(str(row.get("error") or "").strip())
    return _span("mcp_calls", ordinal, row.get("ts"), "execute_tool", tool,
                 row.get("latency_ms"), ok, {
                     "gen_ai.tool.name": tool,
                     "fangbridge.server": _slug(row.get("server")) or None,
                     "fangbridge.mcp.method": _slug(row.get("method")) or None,
                     "fangbridge.usage.total_tokens": _int(row.get("tokens")),
                     "error.type": "tool_error" if (ok is False or has_error) else None,
                 })


def _map_proactive(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    raw_servers = row.get("servers")
    servers: list[Any] = raw_servers if isinstance(raw_servers, list) else []
    confidence = _num(row.get("confidence"))
    return _span("proactive-proposals", ordinal, row.get("ts"),
                 "fangbridge.proactive_proposal",
                 _slug(row.get("profile"), "profile"), None, None, {
                     "fangbridge.proactive.profile": _slug(row.get("profile")) or None,
                     "fangbridge.proactive.category": _slug(row.get("category")) or None,
                     "fangbridge.proactive.status": _slug(row.get("status")) or None,
                     "fangbridge.proactive.outcome": _slug(row.get("outcome")) or None,
                     "fangbridge.proactive.confidence": confidence,
                     "fangbridge.proactive.servers": [
                         s for s in (_slug(v) for v in servers[:MAX_SERVERS]) if s],
                 })


def _map_negation_audit(row: dict[str, Any], ordinal: int) -> dict[str, Any] | None:
    tool = _slug(row.get("tool")) or None
    decision = _slug(row.get("decisione") or row.get("event")) or None
    return _span("negation-audit", ordinal, row.get("ts"),
                 "fangbridge.policy_decision", tool or "policy", None,
                 decision != "deny", {
                     "gen_ai.tool.name": tool,
                     "gen_ai.conversation.id": _hash_id(
                         row.get("sessione") or row.get("session")),
                     "fangbridge.policy.level": _slug(
                         row.get("livello") or row.get("level")) or None,
                     "fangbridge.policy.channel": _slug(
                         row.get("canale") or row.get("component")) or None,
                     "fangbridge.policy.decision": decision,
                     "fangbridge.policy.rule": _slug(row.get("regola")) or None,
                 })


# nome sorgente -> (file JSONL in logs/, mapper)
SOURCES: dict[str, tuple[str, Callable[[dict[str, Any], int],
                                       dict[str, Any] | None]]] = {
    "gateway-router-metrics": ("gateway-router-metrics.jsonl", _map_gateway),
    "turn_usage": ("turn_usage.jsonl", _map_turn_usage),
    "routing_decisions": ("routing_decisions.jsonl", _map_routing),
    "mcp_calls": ("mcp_calls.jsonl", _map_mcp_calls),
    "proactive-proposals": ("proactive-proposals.jsonl", _map_proactive),
    "negation-audit": ("negation-audit.jsonl", _map_negation_audit),
}


def map_record(source: str, row: dict[str, Any],
               ordinal: int = 0) -> dict[str, Any] | None:
    """Mappa una riga sorgente; None se ts illeggibile/sorgente ignota."""
    entry = SOURCES.get(source)
    if entry is None or not isinstance(row, dict):
        return None
    return entry[1](row, ordinal)


def iter_mapped(lines: Iterable[str], source: str) -> Iterator[dict[str, Any]]:
    for ordinal, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        record = map_record(source, row, ordinal)
        if record is not None:
            yield record


def export(logs_dir: str | Path, out_path: str | Path,
           sources: Iterable[str] | None = None,
           limit_per_source: int | None = None,
           enabled: bool = False) -> dict[str, Any]:
    """Esporta le sorgenti scelte in un JSONL 0600. Off di default.

    Solleva PermissionError senza ``enabled=True`` ne' env flag:
    accendere l'export e' sempre un atto esplicito del chiamante.
    """
    if not enabled and not export_enabled():
        raise PermissionError(
            f"export OTel GenAI spento di default: passare enabled=True "
            f"o {ENV_FLAG}=1")
    logs = Path(logs_dir).expanduser()
    out = Path(out_path).expanduser()
    chosen = list(sources) if sources is not None else list(SOURCES)
    unknown = [name for name in chosen if name not in SOURCES]
    if unknown:
        raise ValueError(f"sorgenti ignote: {unknown}; note: {sorted(SOURCES)}")
    stats: dict[str, Any] = {"schema": SCHEMA, "out": str(out),
                             "exported": 0, "per_source": {}}
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, mode=0o700)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        for name in chosen:
            filename, _ = SOURCES[name]
            path = logs / filename
            count = 0
            if path.exists():
                with path.open(encoding="utf-8", errors="replace") as src:
                    for record in iter_mapped(src, name):
                        if limit_per_source is not None and count >= limit_per_source:
                            break
                        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                        count += 1
            stats["per_source"][name] = count
            stats["exported"] += count
    stats["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return stats
