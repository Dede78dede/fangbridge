import os
#!/usr/bin/env python3
"""FangBridge Gateway Proxy v2 — OpenAI-compatible, con fallback e rollback."""
import json, os, urllib.request, urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

PORT = 8081
CAPS_FILE = os.path.expanduser("~/.deepseek/data/capabilities.json")
CONFIG_FILE = os.path.expanduser("~/.deepseek/config.toml")
CONFIG_BACKUP = os.path.expanduser("~/.deepseek/config.toml.bak")

def get_mode():
    try:
        with open(CAPS_FILE) as f: return json.load(f).get("mode", "FULL")
    except: return "FULL"

def call_ollama_openai(messages, model="gemma3:1b"):
    """Ollama /v1/chat/completions — OpenAI-compatible."""
    data = json.dumps({"model":model, "messages":messages, "stream":False}).encode()
    req = urllib.request.Request("http://localhost:11434/v1/chat/completions", data=data,
                                 headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def call_deepseek_direct(messages, stream=False):
    """Passthrough to DeepSeek API."""
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    data = json.dumps({"model":"deepseek-chat", "messages":messages, "stream":stream}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=data,
                                 headers={"Content-Type":"application/json", "Authorization":f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def route(messages, stream=False):
    mode = get_mode()
    prompt = messages[-1].get("content","") if messages else ""
    words = len(prompt.split())
    is_complex = words > 200 or any(kw in prompt.lower() for kw in ["deploy","refactor","audit","optimize","complex","security","architect"])
    
    # Strategy
    if mode == "LOCAL" or mode == "OFFLINE" or (mode == "FREE" and not is_complex):
        return call_ollama_openai(messages), "ollama (local)"
    elif is_complex and mode in ("FULL", "CLOUD"):
        return call_deepseek_direct(messages, stream), "deepseek (pay)"
    elif mode in ("FULL", "FREE"):
        try:
            return call_ollama_openai(messages, "gemma3:1b"), "ollama (free)"
        except:
            return call_deepseek_direct(messages, stream), "deepseek (fallback)"
    else:
        try:
            return call_ollama_openai(messages), "ollama (fallback)"
        except:
            return {"error": "No backend available", "mode": mode}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length)
        try:
            req = json.loads(body)
            result, backend = route(req.get("messages",[]), req.get("stream",False))
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.end_headers()
            result["_routed_via"] = backend
            self.wfile.write(json.dumps(result).encode())
        except Exception as e:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"error":str(e)[:200]}).encode())
    
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"status":"FangBridge Proxy v2","mode":get_mode()}).encode())
    
    def log_message(self,*a): pass

if __name__=="__main__":
    HTTPServer(('127.0.0.1',PORT), Handler).serve_forever()
