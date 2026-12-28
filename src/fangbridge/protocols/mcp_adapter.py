"""Legacy async-module MCP adapter with canonical lifecycle semantics.

New stdio servers should use mcp-servers/fang_mcp_common.py; this adapter
keeps the same initialize/notification/ping/error contract for async modules.
"""
import asyncio, inspect, json
from typing import Any

def _error(rid: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc":"2.0","id":rid,"error":{"code":code,"message":message}}

def _schema(handler: Any) -> dict[str, Any]:
    meta = getattr(handler, "__mcp_tool__", None)
    if isinstance(meta, dict) and isinstance(meta.get("inputSchema"), dict):
        return meta["inputSchema"]
    props: dict[str, Any] = {}; required: list[str] = []
    try: params = list(inspect.signature(handler).parameters.values())
    except (TypeError, ValueError): params = []
    for p in params:
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD): continue
        props[p.name] = {"type":"string"}
        if p.default is inspect.Parameter.empty: required.append(p.name)
    schema = {"type":"object","properties":props}
    if required: schema["required"] = required
    return schema

class MCPAdapter:
    def __init__(self, name: str, handlers: dict[str, Any]) -> None:
        self.name = name; self.handlers = handlers if isinstance(handlers, dict) else {}
    async def handle(self, req: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(req, dict) or not isinstance(req.get("method"), str):
            return _error(req.get("id") if isinstance(req,dict) else None,-32600,"Invalid Request")
        method, rid = req["method"], req.get("id", 1)
        if method.startswith("notifications/"): return None
        params = req.get("params", {})
        if params is None: params = {}
        if not isinstance(params, dict): return _error(rid,-32602,"Invalid params")
        if method == "initialize":
            return {"jsonrpc":"2.0","id":rid,"result":{
                "protocolVersion":params.get("protocolVersion","2025-11-25"),
                "capabilities":{"tools":{}},"serverInfo":{"name":self.name,"version":"1"}}}
        if method == "ping":
            return {"jsonrpc":"2.0","id":rid,"result":{}}
        if method == "tools/list":
            tools: list[dict[str, Any]] = []
            for name, handler in self.handlers.items():
                meta_raw=getattr(handler,"__mcp_tool__",{}) or {}
                meta: dict[str, Any] = meta_raw if isinstance(meta_raw,dict) else {}
                desc = meta.get("description", name)
                tools.append({"name":name,"description":desc if isinstance(desc,str) else name,
                              "inputSchema":_schema(handler)})
            return {"jsonrpc":"2.0","id":rid,"result":{"tools":tools}}
        if method == "tools/call":
            tool_name = params.get("name"); args = params.get("arguments", {})
            if not isinstance(tool_name,str) or not isinstance(args,dict):
                return _error(rid,-32602,"Invalid params")
            handler = self.handlers.get(tool_name)
            if handler is None: return _error(rid,-32602,f"Unknown tool: {tool_name}")
            try:
                result = handler(**args)
                if inspect.isawaitable(result): result = await result
                is_error = isinstance(result,dict) and "error" in result
                return {"jsonrpc":"2.0","id":rid,"result":{
                    "content":[{"type":"text","text":json.dumps(result,default=str)}],
                    **({"isError":True} if is_error else {})}}
            except Exception as e:
                return {"jsonrpc":"2.0","id":rid,"result":{
                    "content":[{"type":"text","text":json.dumps({"error":str(e)})}],
                    "isError":True}}
        return _error(rid,-32601,"Method not found")
    def run_stdio(self, stdin: Any = None, stdout: Any = None) -> None:
        import sys
        istream, ostream = stdin or sys.stdin, stdout or sys.stdout
        async def _run() -> None:
            for line in istream:
                if not line.strip(): continue
                resp: dict[str, Any] | None
                try: req=json.loads(line)
                except Exception: resp=_error(None,-32700,"Parse error")
                else: resp=await self.handle(req)
                if resp is not None:
                    ostream.write(json.dumps(resp)+"\n"); ostream.flush()
        asyncio.run(_run())
