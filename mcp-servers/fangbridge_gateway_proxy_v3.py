import os
#!/usr/bin/env python3
"""FangBridge Gateway Proxy v3 — OpenAI-compatible, systemd service, quality routing."""
import json, os, time, urllib.request, urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

PORT = 8081
OLLAMA = "http://localhost:11434"
DEEPSEEK = "https://api.deepseek.com"
CONFIG = os.path.expanduser("~/.deepseek/config.toml")

def get_key():
    try:
        with open(CONFIG) as f:
            for line in f:
                if "api_key" in line and "sk-" in line:
                    return line.split('"')[1]
    except: pass
    return os.environ.get("DEEPSEEK_API_KEY", "")

def check_ollama():
    try:
        req = urllib.request.Request(f"{OLLAMA}/api/tags")
        with urllib.request.urlopen(req, timeout=2) as r: return True
    except: return False

def call_ollama(messages, stream=False):
    data = json.dumps({"model":"gemma3:1b","messages":messages,"stream":False}).encode()
    req = urllib.request.Request(f"{OLLAMA}/v1/chat/completions", data=data,
                                 headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())

def call_deepseek(messages, stream=False):
    data = json.dumps({"model":"deepseek-chat","messages":messages,"stream":stream}).encode()
    req = urllib.request.Request(f"{DEEPSEEK}/v1/chat/completions", data=data,
                                 headers={"Content-Type":"application/json","Authorization":f"Bearer {get_key()}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())

def route(messages, stream=False):
    prompt = messages[-1].get("content","") if messages else ""
    words = len(prompt.split())
    
    # Classify
    if words < 30 and not any(kw in prompt.lower() for kw in ["code","function","class","def","import"]):
        # SIMPLE: use Ollama
        try: return call_ollama(messages), "ollama (0€)"
        except: return call_deepseek(messages, stream), "deepseek (fallback)"
    elif words > 100 or any(kw in prompt.lower() for kw in ["deploy","refactor","audit","security","architect","optimize"]):
        # COMPLEX: use DeepSeek
        try: return call_deepseek(messages, stream), "deepseek (pro)"
        except:
            try: return call_ollama(messages), "ollama (fallback)"
            except: return {"error":"No backend available"}, "none"
    else:
        # MEDIUM: try Ollama first, fallback DeepSeek
        try: return call_ollama(messages), "ollama (0€)"
        except: return call_deepseek(messages, stream), "deepseek (fallback)"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/v1/models","/v1/models/"):
            try:
                if check_ollama():
                    r = urllib.request.Request(f"{OLLAMA}/v1/models")
                else:
                    r = urllib.request.Request(f"{DEEPSEEK}/v1/models",
                        headers={"Authorization":f"Bearer {get_key()}"})
                with urllib.request.urlopen(r, timeout=10) as resp:
                    data = resp.read()
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(data)
            except:
                self.send_response(200); self.end_headers()
                self.wfile.write(b'{"object":"list","data":[]}')
        else:
            self.send_response(200); self.end_headers()
            self.wfile.write(b'{"status":"FangBridge Gateway v3","port":%d}' % PORT)
    
    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length)
        try:
            req = json.loads(body)
            messages = req.get("messages", [])
            stream = req.get("stream", False)
            result, backend = route(messages, stream)
            result["_proxy"] = backend
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        except Exception as e:
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({"error":str(e)[:200]}).encode())
    
    def log_message(self,*a): pass

if __name__ == "__main__":
    print(f"[proxy-v3] Starting on :{PORT}")
    HTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
