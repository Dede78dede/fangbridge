#!/usr/bin/env python3
"""FangBridge MCP Common — template condiviso per server MCP stdio.

Risolve la classe di bug P0 (handshake initialize mancante) per costruzione:
ogni server che usa serve() eredita initialize + notifications + tools/list
+ tools/call con gestione errori uniforme.

Uso in un server:

    from fang_mcp_common import serve

    TOOLS = [
        ("mio_tool", "Descrizione.", {"arg": "str"}),
    ]

    def handler(name, args):
        if name == "mio_tool":
            return {"risultato": args.get("arg", "")}
        return {"error": "tool sconosciuto"}

    if __name__ == "__main__":
        serve("mio-server", "1.0", handler, TOOLS)
"""
import json, sys

def build_tools_list(tools):
    """Da tuple (nome, descrizione, {param: tipo}) alla lista MCP tools."""
    out = []
    for name, desc, params in tools:
        props = {p: {"type": t} for p, t in params.items()}
        schema = {"type": "object", "properties": props}
        if params:
            schema["required"] = list(params.keys())
        out.append({"name": name, "description": desc, "inputSchema": schema})
    return out

def serve(server_name, version, handler, tools):
    """Loop MCP stdio con handshake completo. handler(name, args) -> dict."""

    def handle(req):
        m = req.get("method", "")
        p = req.get("params", {})
        rid = req.get("id", 1)
        if m == "initialize":
            ver = p.get("protocolVersion", "2025-11-25")
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": ver,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": server_name, "version": version}}}
        if m.startswith("notifications/"):
            return None  # le notifiche non prevedono risposta
        if m == "tools/list":
            return {"jsonrpc": "2.0", "id": rid,
                    "result": {"tools": build_tools_list(tools)}}
        if m == "tools/call":
            name = p.get("name", "")
            args = p.get("arguments", {})
            try:
                result = handler(name, args)
                return {"jsonrpc": "2.0", "id": rid, "result": {
                    "content": [{"type": "text",
                                 "text": json.dumps(result, ensure_ascii=False, default=str)}]}}
            except Exception as e:
                return {"jsonrpc": "2.0", "id": rid, "result": {
                    "content": [{"type": "text",
                                 "text": json.dumps({"error": str(e)[:200]})}]}}
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "Unknown"}}

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            resp = handle(json.loads(line.strip()))
            if resp is None:
                continue  # notifiche: nessuna risposta
            print(json.dumps(resp, ensure_ascii=False, default=str), flush=True)
        except Exception:
            print(json.dumps({"jsonrpc": "2.0", "id": 0,
                              "error": {"code": -32700}}), flush=True)


def _initialize_response(req, name, version):
    """Risposta standard al metodo initialize."""
    rid = req.get("id", 1)
    ver = req.get("params", {}).get("protocolVersion", "2025-11-25")
    return {"jsonrpc": "2.0", "id": rid, "result": {
        "protocolVersion": ver,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": name, "version": version}}}


def run_legacy_loop(handle, name="fangbridge-legacy", version="1.0"):
    """Loop stdin retro-compatibile per server legacy esistenti.

    Aggiunge initialize + notifications/initialized (finora assenti nei
    server con boilerplate hand-rolled), delega ogni altro metodo a
    handle(req) del server. handle(req) -> dict JSON-RPC oppure None (skip).
    """
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line.strip())
        except Exception:
            print(json.dumps({"jsonrpc": "2.0", "id": 0,
                              "error": {"code": -32700}}), flush=True)
            continue
        m = req.get("method", "")
        if m == "initialize":
            resp = _initialize_response(req, name, version)
        elif m.startswith("notifications/"):
            continue  # le notifiche non prevedono risposta
        else:
            try:
                resp = handle(req)
            except Exception:
                resp = {"jsonrpc": "2.0", "id": req.get("id", 0),
                        "error": {"code": -32000, "message": "internal error"}}
        if resp is None:
            continue
        print(json.dumps(resp, ensure_ascii=False, default=str), flush=True)
