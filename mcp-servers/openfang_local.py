#!/usr/bin/env python3
"""OpenFang Local MCP Server — 13 tools on :50051 including Virtual File System."""
import json, sys, os, subprocess, time, urllib.request, glob
from http.server import HTTPServer, BaseHTTPRequestHandler

BASE_DIR = os.path.expanduser("~/.deepseek")
WORK_DIR = os.path.expanduser("~")

TOOLS = [
    {"name": "file_read", "description": "Read a file",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "file_write", "description": "Write content to a file",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "file_list", "description": "List files in a directory",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}}},
    {"name": "create_directory", "description": "Create a directory",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "of_apply_patch", "description": "Apply a unified diff patch",
     "inputSchema": {"type": "object", "properties": {"patch": {"type": "string"}}, "required": ["patch"]}},
    {"name": "web_fetch", "description": "Fetch a URL and return content",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
    {"name": "of_web_search", "description": "Search (local file find)",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "shell_exec", "description": "Execute a shell command",
     "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "agent_send", "description": "Send task to an agent (routes to local Ollama)",
     "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}},
    {"name": "agent_spawn", "description": "Spawn a background agent task",
     "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}},
    {"name": "memory_search", "description": "Search OpenFang memory",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "vfs_ls", "description": "Virtual FS: list mount points (/mnt/memory, /mnt/logs, /mnt/config, /mnt/engram)",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}}},
    {"name": "vfs_cat", "description": "Virtual FS: read content from mount points",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
]

def vfs_handler(name, args):
    """Handle Virtual File System commands."""
    if name == "vfs_ls":
        vpath = args.get("path", "/mnt/")
        mounts = {
            "/mnt/": ["memory/", "engram/", "logs/", "config/", "workspace/"],
            "/mnt/memory/": ["L0_raw/", "L1_facts/"],
            "/mnt/engram/": ["entries.json"],
            "/mnt/logs/": os.listdir(os.path.expanduser("~/.deepseek/logs"))[:10],
            "/mnt/config/": ["config.toml", "fangbridge.yaml", "mcp.json"],
            "/mnt/workspace/": os.listdir(WORK_DIR)[:10],
        }
        return {"path": vpath, "entries": mounts.get(vpath, [f"unknown: {vpath}"]), "type": "virtual"}
    
    if name == "vfs_cat":
        vpath = args.get("path", "")
        if vpath.startswith("/mnt/config/"):
            file = vpath.replace("/mnt/config/", "")
            cfg_dir = os.path.expanduser("~/.deepseek")
            fp = os.path.join(cfg_dir, file) if file != "fangbridge.yaml" else os.path.join(cfg_dir, "data/fangbridge.yaml")
            if os.path.exists(fp):
                with open(fp) as f:
                    return {"path": vpath, "content": f.read()[:3000]}
            return {"error": f"not found: {vpath}"}
        if vpath == "/mnt/engram/entries.json":
            r = subprocess.run(["python3", f"{BASE_DIR}/mcp-servers/fangbridge_engram_bridge.py"],
                              input=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                              "params":{"name":"engram_search","arguments":{"query":"*"}}})+"\n",
                              capture_output=True, text=True, timeout=10)
            for line in r.stdout.split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        return {"path": vpath, "content": json.dumps(json.loads(resp["result"]["content"][0]["text"]), indent=2)[:3000]}
                except: pass
        if vpath.startswith("/mnt/logs/"):
            real = vpath.replace("/mnt/logs/", os.path.expanduser("~/.deepseek/logs/"))
            if os.path.exists(real):
                with open(real) as f:
                    return {"path": vpath, "content": f.read()[:3000]}
            return {"error": f"not found: {vpath}"}
        if vpath.startswith("/mnt/workspace/"):
            real = vpath.replace("/mnt/workspace/", WORK_DIR+"/")
            if os.path.exists(real):
                with open(real) as f:
                    return {"path": vpath, "content": f.read()[:3000]}
            return {"error": f"not found: {vpath}"}
        return {"error": f"unknown vpath: {vpath}"}
    
    return None

def execute_tool(name, args):
    if name in ("vfs_ls", "vfs_cat"):
        return vfs_handler(name, args)
    try:
        if name == "file_read":
            path = os.path.expanduser(args.get("path", ""))
            if not os.path.exists(path): return {"error": f"not found: {path}"}
            with open(path) as f: return {"content": f.read()[:5000], "path": path}
        elif name == "file_write":
            path = os.path.expanduser(args["path"])
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, 'w') as f: f.write(args.get("content", ""))
            return {"written": os.path.getsize(path), "path": path}
        elif name == "file_list":
            path = os.path.expanduser(args.get("path", "~"))
            if not os.path.isdir(path): return {"error": f"not dir: {path}"}
            return {"entries": os.listdir(path)[:50], "count": len(os.listdir(path)), "path": path}
        elif name == "create_directory":
            os.makedirs(os.path.expanduser(args["path"]), exist_ok=True)
            return {"created": args["path"]}
        elif name == "of_apply_patch":
            patch = args.get("patch", "")
            tmp = "/tmp/of_patch.diff"
            with open(tmp, 'w') as f: f.write(patch)
            r = subprocess.run(["patch", "-p1", "-i", tmp], capture_output=True, text=True, timeout=10, cwd=WORK_DIR)
            os.remove(tmp)
            return {"stdout": r.stdout[:500], "stderr": r.stderr[:500], "returncode": r.returncode}
        elif name == "web_fetch":
            url = args.get("url", "")
            req = urllib.request.Request(url, headers={"User-Agent": "OpenFang/2.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return {"content": r.read().decode('utf-8', errors='replace')[:3000], "status": r.status}
        elif name == "of_web_search":
            query = args.get("query", "")
            results = []
            for root, dirs, files in os.walk(BASE_DIR):
                for f in files:
                    if query.lower() in f.lower(): results.append(os.path.join(root, f))
                    if len(results) >= 5: break
                if len(results) >= 5: break
            return {"query": query, "results": results, "source": "local"}
        elif name == "shell_exec":
            r = subprocess.run(args["command"], shell=True, capture_output=True, text=True, timeout=30, cwd=WORK_DIR)
            return {"stdout": r.stdout[:2000], "stderr": r.stderr[:500], "returncode": r.returncode}
        elif name in ("agent_send", "agent_spawn"):
            prompt = args.get("prompt", "")
            try:
                data = json.dumps({"model": "gemma3:1b", "prompt": prompt, "stream": False}).encode()
                req = urllib.request.Request("http://localhost:11434/api/generate", data=data, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    return {"response": json.loads(r.read()).get("response", ""), "model": "gemma3:1b", "source": "ollama_local"}
            except Exception as e:
                return {"error": f"Ollama unavailable: {e}"}
        elif name == "memory_search":
            req_body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "memory_search", "arguments": {"query": args["query"]}}})
            r = subprocess.run(["python3", f"{BASE_DIR}/mcp-servers/fangbridge_memory.py"],
                              input=req_body+"\n", capture_output=True, text=True, timeout=15)
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp: return json.loads(resp["result"]["content"][0]["text"])
                except: pass
            return {"results": []}
        return {"error": f"Unknown tool: {name}"}
    except Exception as e:
        return {"error": str(e)}

class OpenFangHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        try: req = json.loads(body)
        except: self.send_error(400); return
        method = req.get("method", ""); rid = req.get("id", 1)
        if method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            params = req.get("params", {})
            result = execute_tool(params.get("name", ""), params.get("arguments", {}))
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result)}]}}
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown: {method}"}}
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(resp).encode())
    def log_message(self, format, *args): pass

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 50051), OpenFangHandler)
    print(f"OpenFang VFS — http://127.0.0.1:50051/mcp — {len(TOOLS)} tools")
    try: server.serve_forever()
    except KeyboardInterrupt: server.shutdown()
