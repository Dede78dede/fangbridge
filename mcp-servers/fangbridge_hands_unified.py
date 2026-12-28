#!/usr/bin/env python3
"""FangBridge Hands Unified — 5 tools, 0€ via Ollama + free providers."""
import json
import os
import subprocess
import time
import urllib.request

OLLAMA="http://localhost:11434/api/generate"; BASE=os.path.expanduser("~/.deepseek/mcp-servers")

def health_pulse():
    return {"ts":time.strftime("%H:%M:%S"),"ollama":_ollama_ok(),"hf":_hf_ok(),"engram":_engram_ok(),
            "ram_mb":_ram(),"disk_pct":_disk(),"services":_svcs()}

def _ollama_ok():
    try:
        r=subprocess.run("curl -s localhost:11434/api/tags",shell=True,capture_output=True,text=True,timeout=3)
        return {"ok":True,"models":len(json.loads(r.stdout).get("models",[]))}
    except: return {"ok":False}

def _hf_ok():
    try:
        req=urllib.request.Request("https://huggingface.co/spaces/example-owner/fangbridge-webui",headers={"User-Agent":"FB/8.3"})
        with urllib.request.urlopen(req,timeout=3) as r: return {"ok":True,"status":r.status}
    except: return {"ok":False}

def _engram_ok():
    try:
        req=urllib.request.Request("http://localhost:7437/search?q=test&limit=1",headers={"User-Agent":"FB/8.3"})
        with urllib.request.urlopen(req,timeout=3) as r: return {"ok":True}
    except: return {"ok":False}

def _ram(): r=subprocess.run("free -m|grep Mem|awk '{print $7}'",shell=True,capture_output=True,text=True); return int(r.stdout.strip()) if r.stdout.strip().isdigit() else 0
def _disk(): r=subprocess.run("df /|tail -1|awk '{print $5}'",shell=True,capture_output=True,text=True); return int(r.stdout.strip().replace("%","")) if r.stdout.strip() else 0

def _svcs():
    s={}
    for n in ["fangbridge-autostart","fangbridge-tui-bridge","fangbridge-websocket","engram-http","openfang-local"]:
        r=subprocess.run(f"systemctl --user is-active {n}.service 2>/dev/null",shell=True,capture_output=True,text=True)
        s[n]=r.returncode==0
    return s

def hands_delegate(task, complexity="auto"):
    if complexity=="auto": complexity="SIMPLE" if len(task.split())<=15 else ("MEDIUM" if len(task.split())<=50 else "COMPLEX")
    if complexity=="SIMPLE":
        try:
            d=json.dumps({"model":"qwen2.5:0.5b","prompt":task,"stream":False}).encode()
            req=urllib.request.Request(OLLAMA,data=d,headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=30) as r:
                return {"provider":"ollama","model":"qwen2.5:0.5b","text":json.loads(r.read()).get("response",""),"cost":0}
        except: pass
    try:
        req=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt":task}}})
        r=subprocess.run(["python3",f"{BASE}/llm_gateway.py"],input=req+"\n",capture_output=True,text=True,timeout=30)
        for line in r.stdout.strip().split("\n"):
            try:
                resp=json.loads(line)
                if "result" in resp: return json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    return {"error":"All providers failed"}

def _ollama_call(model,prompt,timeout=60):
    d=json.dumps({"model":model,"prompt":prompt,"stream":False}).encode()
    req=urllib.request.Request(OLLAMA,data=d,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.loads(r.read()).get("response","")

def hands_ensemble(query):
    steps={}; t0=time.time()
    try: steps["classify"]={"model":"tinyllama","result":_ollama_call("tinyllama:1.1b",f"Classify: {query}",60),"cost":0}
    except: steps["classify"]={"error":"failed"}
    try: steps["summarize"]={"model":"gemma3:1b","result":_ollama_call("gemma3:1b",f"Summarize: {query}",90),"cost":0}
    except: steps["summarize"]={"error":"failed"}
    return {"query":query[:200],"steps":steps,"elapsed_ms":round((time.time()-t0)*1000),"cost":0}

def hands_prefetch():
    r={}
    # Predictive: load frequently used skills from detection history
    hist_file = os.path.expanduser("~/.deepseek/data/skill_detection_history.json")
    try:
        with open(hist_file) as f:
            history = json.load(f)
        # Get top-5 most frequent skills
        freq = {}
        for entry in history:
            for skill in entry.get("activate", []):
                name = skill["name"] if isinstance(skill, dict) else skill
                freq[name] = freq.get(name, 0) + 1
        top_skills = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:5]
        r["predictive_skills"] = [s[0] for s in top_skills]
        r["prediction_confidence"] = f"Based on {len(history)} past detections"
    except:
        r["predictive_skills"] = []

    # Engram context
    try:
        r2=subprocess.run(["/home/linuxbrew/.linuxbrew/bin/engram","search","--query","*","--limit","5","--format","json"],capture_output=True,text=True,timeout=8)
        if r2.returncode==0: r["engram"]=json.loads(r2.stdout) if r2.stdout.strip() else []
    except: r["engram"]=[]

    # Current detection
    try:
        with open(os.path.expanduser("~/.deepseek/data/skill_detection.json")) as f: det=json.load(f)
        r["skills"]=[s["name"] for s in det.get("activate",[])]
    except: r["skills"]=[]
    # Save detection to history for predictive prefetch
    hist_file = os.path.expanduser("~/.deepseek/data/skill_detection_history.json")
    try:
        try:
            with open(hist_file) as f: history = json.load(f)
        except: history = []
        history.append(det)
        if len(history) > 50: history = history[-50:]  # Keep last 50
        with open(hist_file, 'w') as f: json.dump(history, f)
    except: pass


    return {"prefetched":len(r),"data":r,"cost":0}

def hands_status():
    return {"tools":5,"cost":"0€","timer":"fangbridge-hands.timer (5min)"}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"health_pulse","description":"System health: Ollama, HF, Engram, RAM, disk, services. 0€.","inputSchema":{"type":"object","properties":{}}},
            {"name":"hands_delegate","description":"Smart delegation Ollama→Gateway. SIMPLE=0€.","inputSchema":{"type":"object","properties":{"task":{"type":"string"},"complexity":{"type":"string"}},"required":["task"]}},
            {"name":"hands_ensemble","description":"3-model Ollama pipeline (classify→summarize). 0€.","inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
            {"name":"hands_prefetch","description":"Pre-fetch Engram+skills+rules. 0€.","inputSchema":{"type":"object","properties":{}}},
            {"name":"hands_status","description":"Hands system status.","inputSchema":{"type":"object","properties":{}}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        r=health_pulse() if t=="health_pulse" else hands_delegate(a.get("task","")) if t=="hands_delegate" else hands_ensemble(a.get("query","")) if t=="hands_ensemble" else hands_prefetch() if t=="hands_prefetch" else hands_status() if t=="hands_status" else None
        if r: return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
