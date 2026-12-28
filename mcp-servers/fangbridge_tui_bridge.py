# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge TUI Bridge v2 — Full dashboard data on :4202."""
import glob
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT=4203;BASE=os.path.expanduser("~/.deepseek/mcp-servers")
ENGRAM="/home/linuxbrew/.linuxbrew/bin/engram"
GK=os.environ.get("GEMINI_API_KEY","")
stats={"ram":"","disk":"","uptime":"","swappiness":"","online":"NO","dns":"","mcp":0,"memory":{},"engram":0,"timers":{},"openfang":{},"ts":0}

def sh(cmd): return subprocess.run(cmd,shell=True,capture_output=True,text=True,timeout=8).stdout.strip()

def collect():
    global stats
    try:
        stats["ram"]=sh("free -h|grep Mem|awk '{print $3\"/\"$2\" (\"$7\" free)\"}'")
        stats["disk"]=sh("df -h /|tail -1|awk '{print $3\"/\"$2\" (\"$5\")\"}'")
        stats["uptime"]=sh("uptime -p")
        stats["swappiness"]=sh("sysctl -n vm.swappiness")
        stats["online"]="YES" if sh("ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo YES||echo NO")=="YES" else "NO"
        stats["dns"]=sh("grep nameserver /etc/resolv.conf|awk '{print $2}'|tr '\n' ' '")
        stats["mcp"]=len(glob.glob(f"{BASE}/fangbridge_*.py"))
        # Memory
        r=subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],
            input=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_stats","arguments":{}}})+"\n",
            capture_output=True,text=True,timeout=8,env={**os.environ,'GEMINI_API_KEY':GK})
        for line in r.stdout.strip().split("\n"):
            try:
                resp=json.loads(line)
                if "result" in resp: stats["memory"]=json.loads(resp["result"]["content"][0]["text"])
            except: pass
        # Engram
        if os.path.exists(ENGRAM):
            r=subprocess.run([ENGRAM,"list","--json"],capture_output=True,text=True,timeout=5)
            if r.stdout:
                try:
                    d=json.loads(r.stdout)
                    obs=d if isinstance(d,list) else d.get("observations",[])
                    stats["engram"]=len(obs)
                except: pass
        # OpenFang
        try:
            import urllib.request as _ur
            req=_ur.Request("http://127.0.0.1:50051/mcp",data=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode(),headers={"Content-Type":"application/json"})
            with _ur.urlopen(req,timeout=3) as r2:
                of_data=json.loads(r2.read())
                tools=of_data.get("result",{}).get("tools",[])
                stats["openfang"]={'available':True,"tools":len(tools)}
        except:
            stats["openfang"]={'available':False}
        # Timers
        timers={}
        for t in glob.glob(f"{os.path.expanduser('~/.config/systemd/user')}/fangbridge-*.timer"):
            n=os.path.basename(t)
            timers[n]=subprocess.run(f"systemctl --user is-active {n} 2>/dev/null",shell=True,capture_output=True,text=True).stdout.strip()
        stats["timers"]=timers
        stats["ts"]=time.time()
    except: pass

def poller():
    while True:
        collect()
        time.sleep(5)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/status":
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Access-Control-Allow-Origin","*");self.end_headers()
            collect();self.wfile.write(json.dumps(stats,default=str).encode())
        elif self.path=="/sse":
            self.send_response(200);self.send_header("Content-Type","text/event-stream");self.send_header("Cache-Control","no-cache");self.send_header("Access-Control-Allow-Origin","*");self.end_headers()
            while True:
                try: self.wfile.write(f"data: {json.dumps(stats,default=str)}\n\n".encode());self.wfile.flush();time.sleep(3)
                except: break
    def log_message(self,*a): pass

def main() -> None:
    threading.Thread(target=poller,daemon=True).start()
    collect()
    HTTPServer(("127.0.0.1",PORT),H).serve_forever()

if __name__=="__main__": main()