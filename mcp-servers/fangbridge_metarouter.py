#!/usr/bin/env python3
"""Fase175 — Meta-router ibrido MCP shadow (entrypoint Atlas, 5 tool).

Skill light + questo server shadow: schema residente compatto (<700
token stimati), adapter tipizzato su capability_atlas, CLI
scripts/fang-capability resta fallback canonico. Nessuna promozione a
core-lite/default: abilitazione solo via profilo metarouter esplicito,
rollback = rimuovi entry dal profilo. fang_use delega admission ad
Atlas (allowlist SAFE_USE/executor, niente shell/comandi liberi):
shadow/opt_in richiede operator_ok, SECRET mai web/free/skill.
"""
import hashlib
import json
import os
import re
import sys
import pathlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fangbridge.capability_atlas import (  # noqa: E402
    build_atlas, plan_activation, search_cards, show_card, status, use)

MAX_ARGS, MAX_ARG_LEN, MAX_TOTAL = 4, 500, 2000
MAX_TIMEOUT, OUTPUT_CAP = 60.0, 8000
_SECRET_ARG = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|secret|password|passwd|"
    r"authorization)\s*[:=]|\bbearer\s+\S+|\bsk-[A-Za-z0-9_-]{16,}")
_DATA_DENY = ("SECRET mai", "classe dati", "free remote solo")
_atlas = None

_DC = {"type": "string", "enum": ["public", "internal", "secret"]}
_SCOPE = {"type": "string", "enum": ["task", "session"]}
TOOLS = [
    ("fang_search", "Search Atlas capabilities; max3 cards.",
     {"q": "string"}, ["q"]),
    ("fang_show", "Show one Atlas card by id.", {"id": "string"}, ["id"]),
    ("fang_plan", "Plan activation: admission, gate, fallback; no dispatch.",
     {"id": "string", "data_class": _DC, "scope": _SCOPE,
      "operator_ok": "boolean"}, ["id", "data_class"]),
    ("fang_use", "Use allowlisted capability via Atlas admission. "
     "args[0]=query/expr. Shadow/opt-in needs operator_ok.",
     {"id": "string", "data_class": _DC, "scope": _SCOPE,
      "operator_ok": "boolean",
      "args": {"type": "array", "items": {"type": "string"}},
      "timeout": "number"}, ["id", "data_class"]),
    ("fang_status", "Atlas counts, session, promotion state.", None, []),
]


def _get_atlas():
    global _atlas
    if _atlas is None:
        _atlas = build_atlas(ROOT)
    return _atlas


def _err(msg):
    return {"error": msg}


def _check(args, allowed, required):
    if not isinstance(args, dict):
        return "arguments must be object"
    extra = sorted(set(args) - allowed)
    if extra:
        return f"unknown arguments: {extra}"
    for key in required:
        if key not in args:
            return f"missing required: {key}"
    return ""


def _text(args, key, cap):
    val = args.get(key)
    if not isinstance(val, str) or not val.strip() or len(val) > cap \
            or "\x00" in val:
        return None
    return val.strip()


def _gate_args(args, *, with_use=False):
    """Valida id/data_class/scope/operator_ok (+args/timeout). Ritorna dict o error."""
    allowed = {"id", "data_class", "scope", "operator_ok"}
    if with_use:
        allowed |= {"args", "timeout"}
    bad = _check(args, allowed, {"id", "data_class"})
    if bad:
        return _err(bad)
    item_id = _text(args, "id", 120)
    if item_id is None:
        return _err("id: non-empty string <=120")
    if args["data_class"] not in ("public", "internal", "secret"):
        return _err("data_class: public|internal|secret")
    scope = args.get("scope", "task")
    if scope not in ("task", "session"):
        return _err("scope: task|session")
    operator_ok = args.get("operator_ok", False)
    if not isinstance(operator_ok, bool):
        return _err("operator_ok: boolean")
    out = {"id": item_id, "data_class": args["data_class"],
           "scope": scope, "operator_ok": operator_ok}
    if with_use:
        argv = args.get("args", [])
        if not isinstance(argv, list) or len(argv) > MAX_ARGS or \
                any(not isinstance(a, str) or len(a) > MAX_ARG_LEN
                    or "\x00" in a for a in argv) or \
                sum(len(a) for a in argv) > MAX_TOTAL:
            return _err(f"args: array <= {MAX_ARGS} strings "
                        f"<= {MAX_ARG_LEN} chars each")
        if any(_SECRET_ARG.search(a) for a in argv):
            return _err("args: secret-like value rejected, never logged")
        timeout = args.get("timeout", 30.0)
        if isinstance(timeout, bool) or \
                not isinstance(timeout, (int, float)) or timeout <= 0:
            return _err("timeout: positive number, capped 60")
        out.update(argv=argv, timeout=min(float(timeout), MAX_TIMEOUT),
                   timeout_capped=float(timeout) > MAX_TIMEOUT)
    return out


def _fix_data_deny(result):
    """Deny classe-dati vince su needs_operator_ok (precedenza Atlas)."""
    if result.get("decision") == "needs_operator_ok" and any(
            any(m in str(r) for m in _DATA_DENY)
            for r in result.get("reasons", [])):
        result = {**result, "ok": False, "decision": "deny"}
    return result


def _truncate(obj, state):
    if isinstance(obj, str):
        if len(obj) > OUTPUT_CAP:
            state["truncated"] = True
            return obj[:OUTPUT_CAP]
        return obj
    if isinstance(obj, dict):
        return {k: _truncate(v, state) for k, v in obj.items()
                if k != "argv"}
    if isinstance(obj, list):
        return [_truncate(v, state) for v in obj]
    return obj


_KEEP = ("ok", "decision", "result", "latex", "error", "gate", "cached",
         "auto_commit", "auto_push", "ready_to_act", "operator_ok",
         "title", "titles", "papers", "returncode", "latency_ms",
         "child_maxrss_mb", "changed_files", "suggested_message")

def _compact(obj, depth=0):
    """Fase177/P1: vista semantica compatta, niente envelope annidato."""
    if isinstance(obj, str):
        t = obj.strip()
        if t.startswith("{") or t.startswith("["):
            try:
                return _compact(json.JSONDecoder().raw_decode(t)[0], depth + 1)
            except Exception:
                titles = re.findall(r'"title"\s*:\s*"([^"]{10,200})"', t)
                if titles:
                    return {"titles": titles[:3],
                            "note": "output sorgente troncato, titoli estratti"}
        return obj[:1500]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in _KEEP or k in ("admission", "executor", "output",
                                   "activation", "errors", "reasons"):
                out[k] = _compact(v, depth + 1)
        if not out and depth < 3:
            out = {k: _compact(v, depth + 1)
                   for k, v in list(obj.items())[:8]
                   if k not in ("argv", "card", "session", "index")}
        return out
    if isinstance(obj, list):
        return [_compact(v, depth + 1) for v in obj[:5]]
    return obj


def handler(name, args):
    args = args or {}
    if name == "fang_status":
        if bad := _check(args, set(), set()):
            return _err(bad)
        st = status(_get_atlas(), root=ROOT)
        session = st.get("session", {})
        return {"ok": True, "state": "shadow", "counts": {k: st["counts"].get(k) for k in ("capabilities","components","skills","providers","total_cards","capability_states","mcp_profiles","mcp_catalog_servers")},
                "mcp_sources": st["mcp"].get("sources"),
                "runtime_servers": st["mcp"].get("runtime_servers"),
                "profiles": st["mcp"].get("profiles"),
                "session_activations": len(session.get("activations", [])),
                "full_access": session.get("full_access", False),
                "attach_mid_session": st["attach_mid_session"],
                "promotion": "none; profile metarouter only",
                "cli_fallback": "scripts/fang-capability status"}
    if name == "fang_search":
        if bad := _check(args, {"q"}, {"q"}):
            return _err(bad)
        query = _text(args, "q", 200)
        if query is None:
            return _err("q: non-empty string <=200")
        return search_cards(_get_atlas(), query, limit=3)
    if name == "fang_show":
        if bad := _check(args, {"id"}, {"id"}):
            return _err(bad)
        item_id = _text(args, "id", 120)
        if item_id is None:
            return _err("id: non-empty string <=120")
        shown = show_card(_get_atlas(), item_id)
        card = shown.get("card", {}) or {}
        return {"ok": shown.get("ok"), "card": {k: card.get(k) for k in (
            "id", "kind", "state", "level", "mechanism", "when", "gate",
            "data_classes", "trust", "risky", "risk_flags", "privileges",
            "ram_mb", "schema_tokens", "cost", "doc", "restart_required")}}
    if name == "fang_plan":
        gate = _gate_args(args)
        if "error" in gate:
            return gate
        plan = _fix_data_deny(plan_activation(
            _get_atlas(), gate["id"], data_class=gate["data_class"],
            scope=gate["scope"], operator_ok=gate["operator_ok"]))
        card = plan.pop("card", {}) or {}
        plan["card"] = {k: card.get(k) for k in (
            "id", "kind", "state", "mechanism", "gate", "data_classes",
            "restart_required", "doc")}
        return plan
    if name == "fang_use":
        gate = _gate_args(args, with_use=True)
        if "error" in gate:
            return gate
        argv = gate.pop("argv")
        timeout, capped = gate.pop("timeout"), gate.pop("timeout_capped")
        result = _fix_data_deny(use(
            _get_atlas(), gate["id"], root=ROOT,
            query=" ".join(argv), arg=argv[0] if argv else "", args=argv,
            data_class=gate["data_class"], scope=gate["scope"],
            operator_ok=gate["operator_ok"], timeout=timeout))
        raw = json.dumps(result, ensure_ascii=False)
        handle = "sha256:" + hashlib.sha256(raw.encode()).hexdigest()[:16]
        try:
            cache = pathlib.Path.home() / ".local/state/fangbridge/metarouter-cache"
            cache.mkdir(parents=True, exist_ok=True); os.chmod(cache, 0o700)
            f = cache / (handle.split(":")[1] + ".json")
            f.write_text(raw); os.chmod(f, 0o600)
        except Exception:
            handle = "unavailable"
        result = _compact(result)
        result["exact_handle"] = handle
        state = {"truncated": False}
        result = _truncate(result, state)
        result["output_truncated"] = state["truncated"]
        result["output_cap_chars"] = OUTPUT_CAP
        result["timeout_capped"] = capped
        return result
    return _err(f"unknown tool: {name}")


if __name__ == "__main__":
    from fang_mcp_common import serve
    # Timeout server > cap tool: il cap vero e' in _gate_args/Atlas.
    serve("fangbridge-metarouter", "1.1-p3-shadow", handler, TOOLS, timeout=90,
          stateless=True, extensions={"fangbridge.skills-digest": {"state": "shadow",
                              "approval": "operator"},
                              "fangbridge.tasks": {"state": "not_declared"}})
