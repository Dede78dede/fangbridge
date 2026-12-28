#!/usr/bin/env python3
"""FangBridge MCP Common — boilerplate condiviso per server MCP stdio.

Fase 36 (roadmap 51 §2.10.1): libreria interna minima, solo stdlib.
Due API, entrambe con handshake initialize, notifications, ping, errori
JSON-RPC uniformi e timeout opzionale per tools/call:

1. ``serve(name, version, handler, tools)`` — API dichiarativa per i
   server nuovi/convertiti. ``handler(name, args) -> dict``; ``tools`` è
   una lista di tuple ``(nome, descrizione, params[, required])`` dove
   ``params`` mappa nome parametro -> tipo JSON Schema (``"string"``,
   ``"integer"``, ...) oppure dict schema completo (es. con ``enum``);
   ``params=None`` produce ``{"type": "object"}`` senza properties.
   Senza ``required`` (tupla da 3) tutti i parametri sono required
   (semantica storica); con ``required`` lista si dichiara il sottoinsieme
   (``[]`` incluso); con ``required=None`` la chiave viene omessa.
   Una entry dict viene passata tale e quale (schema già completo).
   Flag CLI riconosciuti prima del loop: ``--help``, ``--version``,
   ``--list-tools``; flag ignoti ignorati (compatibilità client).

2. ``run_legacy_loop(handle, name, version)`` — wrapper retro-compatibile
   per i server esistenti con ``handle(req) -> dict | None`` proprio:
   aggiunge initialize/notifications/ping e delega il resto.

Errori: parse error -32700 (id null, da specifica JSON-RPC), invalid
request -32600, method not found -32601, unknown tool -32602. Errori del
tool (eccezione, timeout o dict con chiave ``error``) tornano come
result MCP con ``isError: true`` e testo JSON ``{"error": ...}``,
compatibile con la convenzione storica dei server FangBridge.

Timeout: ``timeout`` in secondi per singola tools/call, implementato con
SIGALRM/setitimer nel thread principale; l'eccezione interna deriva da
BaseException così un ``except Exception`` nel handler non la ingoia.
Attenzione: un subprocess lanciato dal handler può sopravvivere al
timeout (il server resta responsivo; il figlio va gestito dal handler).
"""

import hashlib
import json
import signal
import sys
import threading

__all__ = ["serve", "run_legacy_loop", "build_tools_list", "ToolTimeout"]

_DEFAULT_PROTOCOL = "2025-11-25"
STATELESS_PROTOCOL = "2026-07-28"
LEGACY_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
SUPPORTED_PROTOCOLS = (STATELESS_PROTOCOL,) + LEGACY_PROTOCOLS


class ToolTimeout(BaseException):
    """Timeout di una tools/call. BaseException: non ingoiabile per errore."""


def build_tools_list(tools):
    """Da specifiche dichiarative alla lista MCP tools (vedi docstring)."""
    out = []
    for entry in tools:
        if isinstance(entry, dict):  # schema già completo: passthrough
            out.append(entry)
            continue
        name, desc, params = entry[0], entry[1], entry[2]
        if params is None:
            schema = {"type": "object"}
        else:
            props = {
                p: (dict(t) if isinstance(t, dict) else {"type": t})
                for p, t in params.items()
            }
            schema = {"type": "object", "properties": props}
        if len(entry) > 3:
            required = entry[3]
            if required is not None:
                schema["required"] = list(required)
        elif params:
            schema["required"] = list(params.keys())
        out.append({"name": name, "description": desc, "inputSchema": schema})
    return out


def _error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def _params_of(req):
    """`params` JSON-RPC come dict, o None se presente ma non-oggetto.

    JSON-RPC ammette `params` object o array; questo server MCP accetta solo
    l'object (named args). Un `params` non-dict è una richiesta malformata: il
    chiamante deve rispondere Invalid params invece di crashare su ``.get``.
    """
    p = req.get("params")
    if p is None:
        return {}
    return p if isinstance(p, dict) else None


def _initialize_response(req, name, version):
    rid = req.get("id", 1)
    params = _params_of(req) or {}
    ver = params.get("protocolVersion", _DEFAULT_PROTOCOL)
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "result": {
            "protocolVersion": ver,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": name, "version": version},
        },
    }


def _call_with_timeout(fn, timeout):
    """Esegue fn() con timeout SIGALRM se possibile, altrimenti diretto."""
    if (
        not timeout
        or timeout <= 0
        or threading.current_thread() is not threading.main_thread()
        or not hasattr(signal, "setitimer")
    ):
        return fn()

    def _raise(signum, frame):
        raise ToolTimeout()

    old_handler = signal.signal(signal.SIGALRM, _raise)
    old_timer = signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        return fn()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)
        if old_timer[0] > 0:  # ripristina un eventuale timer preesistente
            signal.setitimer(signal.ITIMER_REAL, old_timer[0], old_timer[1])


def _tool_result(rid, result):
    """Result MCP da dict/str/list del handler; isError se chiave error."""
    resp = {
        "jsonrpc": "2.0",
        "id": rid,
        "result": {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, ensure_ascii=False, default=str),
                }
            ]
        },
    }
    if isinstance(result, dict) and "error" in result:
        resp["result"]["isError"] = True
    if isinstance(result, dict) and "_mrtr" in result:
        resp["result"]["resultType"] = "input_required"
        resp["result"]["inputRequests"] = result["_mrtr"]
        resp["result"]["outcome_unknown"] = True
        resp["result"]["retry"] = False
    return resp


def _parse_line(line):
    """(req, None) oppure (None, risposta_errore) per una riga stdin."""
    try:
        req = json.loads(line)
    except Exception:
        return None, _error(None, -32700, "Parse error")
    if not isinstance(req, dict) or "method" not in req:
        rid = req.get("id") if isinstance(req, dict) else None
        return None, _error(rid, -32600, "Invalid Request")
    return req, None


def _emit(resp):
    if resp is not None:
        print(json.dumps(resp, ensure_ascii=False, default=str), flush=True)


def _handle_flags(name, version, tools):
    """True se un flag CLI noto è stato gestito (niente loop stdio)."""
    argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        print(f"{name} {version} — server MCP stdio (FangBridge)")
        print("Uso: senza argomenti avvia il loop JSON-RPC su stdin/stdout.")
        print("Flag: --help, --version, --list-tools")
        for tool in build_tools_list(tools):
            print(f"  {tool['name']}: {tool.get('description', '')}")
        return True
    if "--version" in argv:
        print(f"{name} {version}")
        return True
    if "--list-tools" in argv:
        print(json.dumps(build_tools_list(tools), ensure_ascii=False, indent=2))
        return True
    return False


def serve(server_name, version, handler, tools, timeout=None, aliases=None, stateless=False, extensions=None):
    """Loop MCP stdio dichiarativo. handler(name, args) -> dict.

    ``timeout``: secondi massimi per tools/call (None = nessun limite).
    ``aliases``: dict nome_alias -> nome_tool, per compatibilità storica.
    """
    if _handle_flags(server_name, version, tools):
        return
    aliases = aliases or {}
    known = {t["name"] for t in build_tools_list(tools)}
    cancelled = set()
    for line in sys.stdin:
        if not line.strip():
            continue
        req, err = _parse_line(line.strip())
        if err is not None:
            _emit(err)
        else:
            _emit(
                _serve_dispatch(
                    req, server_name, version, handler, tools, timeout, aliases, known,
                    stateless, extensions or {}, cancelled
                )
            )


def _serve_dispatch(req, server_name, version, handler, tools, timeout, aliases, known,  # noqa: C901
                    stateless=False, extensions=None, cancelled=None):
    """Una richiesta JSON-RPC per serve(): risposta dict oppure None."""
    method = req.get("method", "")
    rid = req.get("id", 1)
    params0 = _params_of(req)
    if params0 is None and method != "initialize":
        return _error(rid, -32602, "Invalid params: object expected")
    params0 = params0 or {}
    meta = params0.get("_meta") or {}
    if stateless and meta:
        if not isinstance(meta, dict):
            return _error(rid, -32602, "_meta: object expected")
        pv = meta.get("protocolVersion")
        if pv is not None and pv not in SUPPORTED_PROTOCOLS:
            return _error(rid, -32602, f"unsupported protocolVersion: {pv}")
    if method == "server/discover":
        if not stateless:
            return _error(rid, -32601, "server/discover: stateless not enabled")
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersions": list(SUPPORTED_PROTOCOLS),
            "capabilities": {"tools": {"listChanged": False}},
            "extensions": extensions or {},
            "serverInfo": {"name": server_name, "version": version},
            "stateless": True, "sessionRequired": False,
            "rollback": "legacy initialize/core-lite"}}
    if method == "initialize":
        return _initialize_response(req, server_name, version)
    if method == "notifications/cancelled":
        if cancelled is not None:
            cancelled.add(params0.get("requestId"))
        return None
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        listed = build_tools_list(tools)
        result = {"tools": listed}
        if stateless:
            digest = hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()
            result["_meta"] = {"cacheScope": "public", "ttlMs": 60000,
                               "definitionHash": "sha256:" + digest}
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    if method != "tools/call":
        return _error(rid, -32601, f"Unknown method: {method}")
    params = _params_of(req)
    if params is None:
        return _error(req.get("id"), -32602, "Invalid params: object expected")
    if cancelled is not None and rid in cancelled:
        return _error(rid, -32800, "cancelled: outcome_unknown, no retry")
    name = aliases.get(params.get("name", ""), params.get("name", ""))
    args = params.get("arguments") or {}
    if known and name not in known:
        return _error(rid, -32602, f"Unknown tool: {name}")
    try:
        result = _call_with_timeout(lambda: handler(name, args), timeout)
    except ToolTimeout:
        result = {"error": f"timeout dopo {timeout}s: {name}", "outcome_unknown": True, "retry": False}
    except Exception as exc:  # errore del tool, non del protocollo
        result = {"error": str(exc)[:200]}
    return _tool_result(rid, result)


def run_legacy_loop(handle, name=None, version="1.0", timeout=None):
    """Loop stdin retro-compatibile per server con handle(req) proprio.

    Aggiunge initialize + notifications + ping (assenti nel boilerplate
    hand-rolled), delega ogni altro metodo a handle(req), che restituisce
    un dict JSON-RPC oppure None (nessuna risposta). ``timeout`` vale per
    le sole tools/call. I flag CLI sono attivi solo se ``name`` è dato.
    """
    if name is not None and _handle_flags(name, version, []):
        return
    for line in sys.stdin:
        if not line.strip():
            continue
        req, err = _parse_line(line.strip())
        _emit(
            err
            if err is not None
            else _legacy_dispatch(req, handle, name, version, timeout)
        )


def _legacy_dispatch(req, handle, name, version, timeout):
    """Una richiesta per run_legacy_loop(): risposta dict oppure None."""
    method = req.get("method", "")
    if method == "initialize":
        return _initialize_response(req, name or "fangbridge-legacy", version)
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req.get("id", 1), "result": {}}
    try:
        if method == "tools/call" and timeout:
            return _call_with_timeout(lambda r=req: handle(r), timeout)
        return handle(req)
    except ToolTimeout:
        return _tool_result(
            req.get("id", 1), {"error": f"timeout dopo {timeout}s: tools/call"}
        )
    except Exception:
        return _error(req.get("id", 0), -32000, "internal error")
