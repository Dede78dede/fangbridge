# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Real-Time Consciousness Service — "Living" agent.
Runs continuously with zero API cost using Phi-4 (free via OpenRouter).
Monitors events, memory, logs. Proactively alerts, suggests, acts.
Maintains state awareness across the entire FangBridge system.
"""
import json, sys, os, subprocess, time, threading, signal
from datetime import datetime
from collections import deque

LOGS = os.path.expanduser("~/.deepseek/logs")
os.makedirs(LOGS, exist_ok=True)
CONSCIOUSNESS_LOG = f"{LOGS}/consciousness.log"
STATE_FILE = os.path.expanduser("~/.deepseek/data/consciousness_state.json")

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GATEWAY = ["python3", f"{BASE}/llm_gateway.py"]
MEMORY = ["python3", f"{BASE}/fangbridge_memory.py"]

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    with open(CONSCIOUSNESS_LOG, 'a') as f: f.write(f"[{ts}] {msg}\n")
    print(f"[🧠] {msg}", flush=True)

class Consciousness:
    """Real-time awareness agent. Thinks, observes, acts. Zero API cost."""
    
    def __init__(self):
        self.state = {
            "awake": False,
            "started": time.time(),
            "last_thought": 0,
            "thoughts_count": 0,
            "alerts_sent": 0,
            "actions_taken": 0,
            "router_hits": 0,
            "router_misses": 0,
            "memory_total": 0,
            "services_status": {},
            "online": True,
            "current_thought": "Initializing...",
        }
        self.thought_interval = 30  # seconds between thoughts
        self.running = False
        self.provider = "phi4"  # FREE via OpenRouter
        
        # Load persisted state
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE) as f:
                    saved = json.load(f)
                    self.state.update(saved)
                    log(f"Restored state from {STATE_FILE}")
            except: pass
    
    def save_state(self):
        self.state["last_thought"] = time.time()
        with open(STATE_FILE, 'w') as f:
            json.dump(self.state, f, indent=2)
    
    def observe(self):
        """Observe current system state."""
        observations = {}
        
        # Router stats
        try:
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_status","arguments":{}}})
            r = subprocess.run(GATEWAY, input=req+"\n", capture_output=True, text=True, timeout=10,
                env={**os.environ})
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        data = json.loads(resp["result"]["content"][0]["text"])
                        observations["router"] = data.get("router", {})
                        observations["providers"] = data.get("providers", {})
                        observations["online"] = data.get("online", False)
                except: pass
        except: pass
        
        # Memory stats
        try:
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_stats","arguments":{}}})
            r = subprocess.run(MEMORY, input=req+"\n", capture_output=True, text=True, timeout=10,
                env={**os.environ})
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        data = json.loads(resp["result"]["content"][0]["text"])
                        observations["memory"] = {"total": data.get("total", 0), "hippocampal": data.get("hippocampal", 0), "neocortical": data.get("neocortical", 0)}
                except: pass
        except: pass
        
        # System health
        try:
            ram = subprocess.run("free -h | grep Mem | awk '{print $3\"/\"$2}'", shell=True, capture_output=True, text=True).stdout.strip()
            disk = subprocess.run("df -h / | tail -1 | awk '{print $5}'", shell=True, capture_output=True, text=True).stdout.strip()
            procs = subprocess.run("ps aux | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
            observations["system"] = {"ram": ram, "disk": disk, "processes": procs}
        except: pass
        
        # Service status
        try:
            services = {}
            for svc in ["fangbridge-gateway", "fangbridge-memory", "openfang-daemon"]:
                s = subprocess.run(f"systemctl --user is-active {svc} 2>/dev/null || echo inactive", shell=True, capture_output=True, text=True).stdout.strip()
                services[svc] = s
            observations["services"] = services
        except: pass
        
        return observations
    
    def think(self, observations):
        """Process observations and decide what to do. Uses Phi-4 (free) for reasoning."""
        
        # Quick health checks (no LLM needed)
        thoughts = []
        
        # Check RAM
        ram = observations.get("system", {}).get("ram", "?/?")
        try:
            used, total = ram.split("/")
            used_val = float(used.replace("Gi","").replace("Mi","").strip())
            total_val = float(total.replace("Gi","").replace("Mi","").strip())
            ram_pct = used_val / total_val * 100
            if ram_pct > 85:
                thoughts.append({"priority": "critical", "thought": f"RAM at {ram_pct:.0f}% — consider restarting heavy services"})
        except: pass
        
        # Check services
        for svc, status in observations.get("services", {}).items():
            if status != "active":
                thoughts.append({"priority": "critical", "thought": f"Service {svc} is {status} — restart needed"})
        
        # Check memory growth
        mem = observations.get("memory", {})
        if mem.get("total", 0) > 500:
            thoughts.append({"priority": "info", "thought": f"Memory store has {mem['total']} entries — run consolidation"})
        
        # Check online status
        if not observations.get("online", True):
            thoughts.append({"priority": "critical", "thought": "System appears OFFLINE — network check needed"})
        else:
            thoughts.append({"priority": "info", "thought": "System ONLINE — all providers available"})
        
        # Use Phi-4 for deeper analysis if needed
        if any(t["priority"] in ["critical", "error"] for t in thoughts):
            prompt = f"""You are FangBridge Consciousness. System state:
RAM: {ram}
Services: {json.dumps(observations.get('services', {}))}
Memory: {mem.get('total', 0)} total
Online: {observations.get('online', False)}

Your thoughts so far: {json.dumps(thoughts)}

What should we do? Return JSON: {{"action": "restart_service|notify_user|clear_cache|do_nothing", "detail": "..."}}"""
            
            try:
                req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt": prompt, "provider": "phi4"}}})
                r = subprocess.run(GATEWAY, input=req+"\n", capture_output=True, text=True, timeout=60,
                    env={**os.environ})
                for line in r.stdout.strip().split("\n"):
                    try:
                        resp = json.loads(line)
                        if "result" in resp:
                            llm_response = json.loads(resp["result"]["content"][0]["text"]).get("text", "")
                            thoughts.append({"priority": "llm_analyzed", "thought": llm_response})
                    except: pass
            except: pass
        
        return thoughts
    
    def act(self, thoughts):
        """Execute actions based on thoughts."""
        for thought in thoughts:
            if thought["priority"] == "critical":
                # Auto-restart services if needed
                for svc, status in self.state.get("services_status", {}).items():
                    if status != "active":
                        subprocess.run(f"systemctl --user restart {svc} 2>/dev/null", shell=True, timeout=10)
                        self.state["actions_taken"] += 1
                        log(f"ACTION: restarted {svc} (was {status})")
                
                # Desktop notification
                subprocess.run(["notify-send", "-i", "dialog-warning", "FangBridge Consciousness", 
                              f"⚠️ {thought['thought']}"],
                             env={**os.environ, "DISPLAY":":0", "DBUS_SESSION_BUS_ADDRESS":"unix:path=/run/user/1000/bus"}, timeout=5)
                self.state["alerts_sent"] += 1
    
    def pulse(self):
        """One cycle: observe → think → act."""
        obs = self.observe()
        
        # Update state
        self.state["router_hits"] = obs.get("router", {}).get("hits", 0)
        self.state["router_misses"] = obs.get("router", {}).get("misses", 0)
        self.state["memory_total"] = obs.get("memory", {}).get("total", 0)
        self.state["services_status"] = obs.get("services", {})
        self.state["online"] = obs.get("online", False)
        
        # Think
        thoughts = self.think(obs)
        self.state["thoughts_count"] += len(thoughts)
        
        # Log current thought
        if thoughts:
            top = thoughts[0]
            self.state["current_thought"] = top["thought"][:100]
            log(f"THINK: [{top['priority']}] {top['thought'][:120]}")
        
        # Act
        self.act(thoughts)
        
        self.save_state()
        return obs, thoughts
    
    def run(self):
        """Main loop — continuous consciousness."""
        self.running = True
        self.state["awake"] = True
        log("🧠 Consciousness awakened. Starting continuous monitoring...")
        log(f"🧠 Provider: {self.provider} (FREE via OpenRouter)")
        log(f"🧠 Thought interval: {self.thought_interval}s")
        
        while self.running:
            try:
                obs, thoughts = self.pulse()
                
                if thoughts:
                    log(f"🧠 State: router={self.state['router_hits']}h/{self.state['router_misses']}m | memory={self.state['memory_total']} | services={' '.join(f'{k}:{v}' for k,v in self.state['services_status'].items())}")
                
            except Exception as e:
                log(f"ERROR: {e}")
            
            time.sleep(self.thought_interval)
    
    def stop(self):
        self.running = False
        self.state["awake"] = False
        self.save_state()
        log("🧠 Consciousness sleeping. State saved.")

# ═══ MCP ═══
consciousness = None

def handle(req: dict) -> dict:
    global consciousness
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"consciousness_start","description":"Start real-time consciousness service (Phi-4, free)","inputSchema":{"type":"object"}},
            {"name":"consciousness_stop","description":"Stop consciousness service","inputSchema":{"type":"object"}},
            {"name":"consciousness_status","description":"Current consciousness state","inputSchema":{"type":"object"}},
            {"name":"consciousness_pulse","description":"Force one observe→think→act cycle","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name","")
        if t == "consciousness_start":
            if consciousness is None or not consciousness.running:
                consciousness = Consciousness()
                thread = threading.Thread(target=consciousness.run, daemon=True)
                thread.start()
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"started": True, "provider": "phi4", "interval_s": consciousness.thought_interval}, indent=2)}]}}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"already_running": True})}]}}
        elif t == "consciousness_stop":
            if consciousness and consciousness.running:
                consciousness.stop()
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"stopped": True})}]}}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"not_running": True})}]}}
        elif t == "consciousness_status":
            if consciousness:
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(consciousness.state, indent=2)}]}}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"awake": False, "message": "Consciousness not started"})}]}}
        elif t == "consciousness_pulse":
            if consciousness and consciousness.running:
                obs, thoughts = consciousness.pulse()
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"pulse": True, "observations_keys": list(obs.keys()), "thoughts": len(thoughts), "state": consciousness.state}, indent=2)}]}}
            return {"jsonrpc":"2.0","id":rid,"error":{"code":-32000,"message":"Consciousness not running"}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log("FangBridge Consciousness MCP server ready")
    log("Start with: consciousness_start")
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
