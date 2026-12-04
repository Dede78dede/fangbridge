#!/usr/bin/env python3
"""
FangBridge2API — OpenAI-compatible REST API endpoint.
Exposes FangBridge gateway + Meta-Router via standard /v1/chat/completions.
Any OpenAI-compatible client (VS Code, curl, scripts) can use it.

Usage:
  python3 fangbridge2api.py                    # Start on :4200
  python3 fangbridge2api.py --port 4200 --key mysecret  # With API key

Endpoints:
  GET  /v1/models         → List available providers
  POST /v1/chat/completions → Chat (OpenAI-compatible)
  GET  /health            → Health check
  GET  /dashboard.html    → Live dashboard (auto-refresh)
"""

import json, sys, os, subprocess, time, threading
try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

PORT = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "--port" else 4200
API_KEY = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--key" else None

GATEWAY = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")
METAROUTER = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_meta_router.py")

def call_gateway(prompt: str, provider: str = None, stream: bool = False) -> dict:
    """Route through LLM Gateway."""
    args = {"prompt": prompt}
    if provider: args["provider"] = provider
    
    params = {"name": "llm_gateway_call", "arguments": args}
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
    
    r = subprocess.run(["python3", GATEWAY], input=json.dumps(payload)+"\n",
                      capture_output=True, text=True, timeout=60,
                      env={**os.environ, "FANGBRIDGE_TRUST": "remote"})
    
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                text = resp["result"]["content"][0]["text"]
                data = json.loads(text) if isinstance(text, str) else text
                return data if isinstance(data, dict) else {"text": str(data)}
        except: pass
    return {"error": "Gateway returned no response"}

def call_metarouter(prompt: str) -> dict:
    """Route through Meta-Router for specialized tasks."""
    params = {"name": "fang_call", "arguments": {"prompt": prompt}}
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
    
    r = subprocess.run(["python3", METAROUTER], input=json.dumps(payload)+"\n",
                      capture_output=True, text=True, timeout=30,
                      env={**os.environ, "FANGBRIDGE_TRUST": "remote"})
    
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except: pass
    return {"error": "Meta-Router returned no response"}

class FangAPI(BaseHTTPRequestHandler):
    def _json(self, data: dict, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        origin = CORS_ALLOW if CORS_ALLOW else "null"
        self.send_header("Access-Control-Allow-Origin", origin)
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
    
    def _check_auth(self) -> bool:
        # F1-06: fail-closed — senza API_KEY nessun endpoint sensibile e' accessibile
        if not API_KEY: return False
        auth = self.headers.get("Authorization", "")
        return auth == f"Bearer {API_KEY}"
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", CORS_ALLOW if CORS_ALLOW else "null")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
    
    def do_GET(self):
        path = urlparse(self.path).path
        
        # F1-06: endpoint sensibili richiedono auth (health e models restano pubblici)
        if path in ("/v1/memory", "/dashboard.html", "/chat.html"):
            if not self._check_auth():
                self._json({"error": "Unauthorized"}, 401)
                return

        if path == "/v1/models":
            models = [
                {"id": "fangbridge-free", "object": "model", "owned_by": "fangbridge"},
                {"id": "pollinations", "object": "model", "owned_by": "pollinations"},
                {"id": "gemini-flash", "object": "model", "owned_by": "google"},
                {"id": "cloudflare-llama", "object": "model", "owned_by": "cloudflare"},
                {"id": "cerebras-llama", "object": "model", "owned_by": "cerebras"},
                {"id": "mistral-codestral", "object": "model", "owned_by": "mistral"},
            ]
            self._json({"object": "list", "data": models})
        
        elif path == "/health":
            self._json({
                "status": "healthy",
                "gateway": "online" if os.path.exists(GATEWAY) else "offline",
                "meta_router": "online" if os.path.exists(METAROUTER) else "offline",
                "providers": 20,
                "uptime": round(time.time() - START_TIME)
            })
        
        elif path == "/v1/memory":
            # Retrieve recent conversation from shared memory
            mem_server = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_memory.py")
            params = {"name": "memory_retrieve", "arguments": {"query": "recent phone chat"}}
            payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":params})
            r = subprocess.run(["python3", mem_server], input=payload+"\n",
                             capture_output=True, text=True, timeout=5)
            mem_data = []
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        text = resp["result"]["content"][0]["text"]
                        inner = json.loads(text) if isinstance(text, str) else text
                        if isinstance(inner, list):
                            mem_data = inner[:20]
                except: pass
            self._json({"memory": mem_data, "count": len(mem_data)})
        
        elif path == "/dashboard.html" or path == "/chat.html":
            fname = "dashboard.html" if path == "/dashboard.html" else "chat.html"
            fpath = os.path.expanduser(f"~/.deepseek/data/{fname}")
            if os.path.exists(fpath):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                with open(fpath, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self._json({"error": f"{fname} not found"}, 404)
        
        else:
            self._json({
                "fangbridge_api": "v2.1",
                "endpoints": {
                    "chat": "POST /v1/chat/completions",
                    "models": "GET /v1/models",
                    "health": "GET /health",
                    "dashboard": "GET /dashboard.html"
                },
                "docs": "OpenAI-compatible. Use model='fangbridge-free' for auto-routing."
            })
    
    def do_POST(self):
        if not self._check_auth():
            self._json({"error": "Unauthorized"}, 401)
            return
        
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length > 0 else {}
        
        if path == "/v1/memory":
            # Store a conversation turn in shared memory
            content_to_store = body.get("content", "")
            role = body.get("role", "user")
            mem_server = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_memory.py")
            store_params = {"name": "memory_store", "arguments": {
                "content": f"[{role}] phone-chat: {content_to_store[:1000]}",
                "tags": ["phone-chat", role]
            }}
            store_payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":store_params})
            subprocess.run(["python3", mem_server], input=store_payload+"\n",
                         capture_output=True, text=True, timeout=5)
            self._json({"stored": True, "role": role})
        
        elif path == "/v1/chat/completions":
            messages = body.get("messages", [])
            user_msg = messages[-1]["content"] if messages else ""
            model = body.get("model", "fangbridge-free")
            stream = body.get("stream", False)
            provider = None if model in ("fangbridge-free", "fangbridge") else model
            
            # Build system prompt from history if present
            history = ""
            if len(messages) > 1:
                history = "\n".join([f"{m['role']}: {m['content'][:200]}" for m in messages[:-1]])
                user_msg = history + "\n" + user_msg
            
            t0 = time.time()
            
            # Try Meta-Router first for specialized tasks
            meta_result = call_metarouter(user_msg)
            gateway_result = call_gateway(user_msg, provider)
            
            # Merge results
            text = gateway_result.get("text", json.dumps(gateway_result, ensure_ascii=False))
            model_used = gateway_result.get("routed_via", gateway_result.get("model", model))
            latency = round((time.time() - t0) * 1000)
            
            if stream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                chunk = {
                    "id": f"chatcmpl-{int(time.time())}",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model_used,
                    "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": "stop"}]
                }
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")
            else:
                self._json({
                    "id": f"chatcmpl-{int(time.time())}",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": model_used,
                    "choices": [{
                        "index": 0,
                        "message": {"role": "assistant", "content": text},
                        "finish_reason": "stop"
                    }],
                    "usage": {
                        "prompt_tokens": gateway_result.get("_tokens_in", len(user_msg)//4),
                        "completion_tokens": gateway_result.get("_tokens_out", len(text)//4),
                        "total_tokens": gateway_result.get("_tokens_in", 0) + gateway_result.get("_tokens_out", 0)
                    },
                    "_fangbridge": {
                        "routed_via": model_used,
                        "latency_ms": latency,
                        "meta_router": "called" if "error" not in meta_result else "skipped",
                        "cost": 0.0
                    }
                })
        else:
            self._json({"error": "Not found"}, 404)
    
    def log_message(self, format, *args):
        pass  # Silent

CORS_ALLOW = os.environ.get("FANGBRIDGE_CORS", "")  # allowlist, vuoto = same-origin
START_TIME = time.time()

if __name__ == "__main__":
    print(f"""
╔══════════════════════════════════════════╗
║       FangBridge2API v2.1                ║
║  OpenAI-compatible REST endpoint         ║
║  20 free providers • Meta-Router         ║
╠══════════════════════════════════════════╣
║  http://localhost:{PORT}                  ║
║  /v1/chat/completions  (POST)           ║
║  /v1/models             (GET)            ║
║  /health                (GET)            ║
║  /dashboard.html        (GET)            ║
╚══════════════════════════════════════════╝
""")
    if API_KEY:
        print(f"  API Key: {API_KEY[:8]}...")
    print(f"  Test: curl http://localhost:{PORT}/health")
    print()
    
    HOST = "0.0.0.0"
    if HOST not in ("127.0.0.1", "localhost", "") and not API_KEY:
        print("RIFIUTO (fail-closed): bind non-loopback senza API_KEY. Usa --key o bind locale.")
        sys.exit(1)
    server = HTTPServer((HOST, PORT), FangAPI)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()
