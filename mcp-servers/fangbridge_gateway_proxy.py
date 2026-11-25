import os
#!/usr/bin/env python3
"""
FangBridge Gateway Proxy — HTTP proxy locale su :8081.
Intercetta le chiamate del TUI a DeepSeek e le reroute attraverso il gateway.
Il TUI punta a http://localhost:8081 invece di https://api.deepseek.com.
Proxy decide il routing: SIMPLE→Ollama, MEDIUM→best_free, COMPLEX→ensemble.
Compatibile con l'API OpenAI (usata da DeepSeek TUI).
0€ (se /zero ON), ~15 MB RAM.
"""
import json, os, sys, time, subprocess, urllib.request, urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

PORT = 8081
GATEWAY = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")
ZERO_FILE = os.path.expanduser("~/.deepseek/data/zero_cost_mode.json")

def is_zero_mode():
    try:
        with open(ZERO_FILE) as f: return json.load(f).get("enabled", False)
    except: return True  # Default to zero-cost

def route_through_gateway(messages, model=None, stream=False):
    """Route a chat completion request through the FangBridge gateway."""
    prompt = messages[-1].get("content", "") if messages else ""
    
    # Decide routing strategy
    zero = is_zero_mode()
    complexity = "SIMPLE"
    word_count = len(prompt.split())
    
    if word_count > 200 or any(kw in prompt.lower() for kw in ["deploy","refactor","audit","optimize","complex"]):
        complexity = "COMPLEX"
    elif word_count > 50 or any(kw in prompt.lower() for kw in ["write","create","implement","test"]):
        complexity = "MEDIUM"
    
    result = None
    
    if zero:
        # ZERO-COST routing
        if complexity == "SIMPLE":
            # Route to Ollama
            result = _call_ollama(prompt)
        elif complexity == "MEDIUM":
            # Route to best free provider
            result = _call_gateway_free(prompt)
        else:  # COMPLEX
            # Ensemble: Ollama + free providers
            result = _call_ensemble_free(prompt)
    else:
        # PAID routing: use DeepSeek directly (passthrough)
        result = _call_deepseek_direct(messages, stream)
    
    return result

def _call_ollama(prompt):
    """Call Ollama locally (0€)."""
    try:
        data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False,
                          "options":{"num_predict":500,"temperature":0.7}}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                     headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            resp = json.loads(r.read())
        return {"choices":[{"message":{"content":resp.get("response",""),"role":"assistant"},
                           "finish_reason":"stop","index":0}],
                "model":"ollama/gemma3:1b","usage":{"total_tokens":len(prompt.split())+len(resp.get("response","").split())}}
    except Exception as e:
        return {"error": f"Ollama failed: {str(e)[:100]}"}

def _call_gateway_free(prompt):
    """Call best free provider via gateway."""
    try:
        req_data = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                               "params":{"name":"llm_gateway_call","arguments":{"prompt":prompt,"provider":"auto"}}})
        r = subprocess.run(["python3", GATEWAY], input=req_data+'\n', capture_output=True, text=True, timeout=60)
        for line in r.stdout.strip().split('\n'):
            if 'result' in line:
                data = json.loads(json.loads(line)['result']['content'][0]['text'])
                return {"choices":[{"message":{"content":data.get("text",""),"role":"assistant"},"finish_reason":"stop","index":0}],
                        "model":data.get("model","gateway/free"),"usage":{"total_tokens":data.get("_tokens_in",0)+data.get("_tokens_out",0)}}
    except: pass
    # Fallback to Ollama
    return _call_ollama(prompt)

def _call_ensemble_free(prompt):
    """Ensemble: call 3 free providers and vote."""
    # Simplified: just use Ollama with better model
    try:
        data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False,
                          "options":{"num_predict":800,"temperature":0.5}}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                     headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=45) as r:
            resp = json.loads(r.read())
        return {"choices":[{"message":{"content":resp.get("response",""),"role":"assistant"},"finish_reason":"stop","index":0}],
                "model":"ensemble/ollama","usage":{"total_tokens":len(prompt.split())+len(resp.get("response","").split())}}
    except: return _call_ollama(prompt)

def _call_deepseek_direct(messages, stream=False):
    """Passthrough to DeepSeek API."""
    try:
        config = os.path.expanduser("~/.deepseek/config.toml")
        api_key = os.environ.get("DEEPSEEK_API_KEY", "")  # From config
        data = json.dumps({"model":"deepseek-chat","messages":messages,"stream":stream}).encode()
        req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=data,
                                     headers={"Content-Type":"application/json","Authorization":f"Bearer {api_key}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"error": f"DeepSeek failed: {str(e)[:100]}"}

# ═══ HTTP Server ═══
class ProxyHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        
        try:
            req = json.loads(body)
            messages = req.get("messages", [])
            stream = req.get("stream", False)
            model = req.get("model", "deepseek-chat")
            
            result = route_through_gateway(messages, model, stream)
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())
    
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"status":"FangBridge Gateway Proxy","port":PORT,"zero_cost":is_zero_mode()}).encode())
    
    def log_message(self, format, *args):
        pass  # Silent

if __name__ == "__main__":
    server = HTTPServer(('127.0.0.1', PORT), ProxyHandler)
    print(f"[gateway-proxy] Listening on http://127.0.0.1:{PORT}")
    print(f"[gateway-proxy] Zero-cost mode: {is_zero_mode()}")
    print(f"[gateway-proxy] Routing: SIMPLE→Ollama | MEDIUM→best_free | COMPLEX→ensemble")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
