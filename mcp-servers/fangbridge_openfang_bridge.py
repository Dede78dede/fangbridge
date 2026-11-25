# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge OpenFang↔Hands Bridge — Connects OpenFang agents with Python Hands.
Also integrates Engram memory and Ubuntu system events.
Unified autonomous layer: OpenFang executes, Hands monitor, Engram remembers.
"""
import json, sys, os, subprocess, time, urllib.request

OPENFANG_URL = "http://127.0.0.1:50051/mcp"
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def log(msg): print(f"[of-bridge] {msg}", file=sys.stderr)

# ═══ 1. OPENFANG BRIDGE ═══
def call_openfang(tool_name, args=None):
    """Call an OpenFang MCP tool via HTTP."""
    try:
        req_body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool_name, "arguments": args or {}}}
        data = json.dumps(req_body).encode()
        request = urllib.request.Request(OPENFANG_URL, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=15) as r:
            resp = json.loads(r.read())
            if "result" in resp:
                return {"ok": True, "data": json.loads(resp["result"]["content"][0]["text"])}
            return {"ok": False, "error": resp.get("error", "no result")}
    except urllib.error.URLError as e:
        return {"ok": False, "error": f"OpenFang offline ({e.reason})"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def list_openfang_tools():
    """List all available OpenFang tools."""
    try:
        req_body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        data = json.dumps(req_body).encode()
        request = urllib.request.Request(OPENFANG_URL, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as r:
            resp = json.loads(r.read())
            if "result" in resp and "tools" in resp["result"]:
                return [t["name"] for t in resp["result"]["tools"]]
    except:
        pass
    return []

# ═══ 2. OPENFANG+HANDS WORKFLOW ═══
def openfang_hand_workflow(task_description):
    """Execute a task: OpenFang agent does the work, Hands monitor, Engram remembers."""
    results = {"task": task_description, "steps": {}, "ts": time.time()}
    
    # Step 1: Dispatch to OpenFang agent
    of_tools = list_openfang_tools()
    results["steps"]["openfang_tools"] = len(of_tools)
    
    # Map task type to OpenFang tool
    if "search" in task_description.lower() or "find" in task_description.lower():
        if "openfang_file_read" in of_tools:
            of_result = call_openfang("openfang_file_read", {"path": task_description.split()[-1]})
            results["steps"]["openfang"] = of_result
    
    # Step 2: Run Hands monitoring (security, test, perf)
    hands_results = {}
    
    # Security watchdog
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"hand_security_watchdog","arguments":{}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_hands.py"],input=req+"\n",capture_output=True,text=True,timeout=15)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    hands_results["security"] = json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    
    # Test runner
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"hand_test_runner","arguments":{}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_hands.py"],input=req+"\n",capture_output=True,text=True,timeout=30)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    hands_results["test"] = json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    
    results["steps"]["hands"] = hands_results
    
    # Step 3: Save to Engram (if available)
    if os.path.exists(ENGRAM_BIN):
        summary = f"OpenFang+Hands workflow: {task_description[:80]}\nResults: {json.dumps(hands_results)[:300]}"
        try:
            subprocess.run([ENGRAM_BIN,"save","--title",f"OF-Hands: {task_description[:60]}",
                          "--content",summary[:500],"--type","observation","--scope","project"],
                         capture_output=True,text=True,timeout=10)
            results["steps"]["engram"] = {"saved": True}
        except:
            results["steps"]["engram"] = {"saved": False}
    
    # Step 4: Save to Memory v6
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_store","arguments":{"content": f"OpenFang+Hands: {task_description[:100]}", "collection": "observation", "tags": ["openfang-hands-bridge"]}}})
        subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],input=req+"\n",capture_output=True,text=True,timeout=15,
                      env={**os.environ,"GEMINI_API_KEY":GEM_KEY})
        results["steps"]["memory"] = {"saved": True}
    except:
        results["steps"]["memory"] = {"saved": False}
    
    return results

# ═══ 3. UBUNTU SYSTEM BRIDGE ═══
def ubuntu_system_overview():
    """Get Ubuntu system stats to feed to OpenFang agents."""
    stats = {}
    
    # RAM
    r = subprocess.run("free -h | grep Mem | awk '{print $3\"/\"$2\" (\"$7\" avail)\"}'", shell=True, capture_output=True, text=True)
    stats["ram"] = r.stdout.strip()
    
    # Disk
    r = subprocess.run("df -h / | tail -1 | awk '{print $3\"/\"$2\" (\"$5\")\"}'", shell=True, capture_output=True, text=True)
    stats["disk"] = r.stdout.strip()
    
    # Processes
    r = subprocess.run("ps aux | wc -l", shell=True, capture_output=True, text=True)
    stats["processes"] = r.stdout.strip()
    
    # Systemd services
    r = subprocess.run("systemctl list-units --type=service --state=running | wc -l", shell=True, capture_output=True, text=True)
    stats["services"] = r.stdout.strip()
    
    # D-Bus events (last 5)
    log_file = os.path.expanduser("~/.deepseek/logs/dbus-events.log")
    if os.path.exists(log_file):
        with open(log_file) as f:
            last_lines = f.readlines()[-5:]
            stats["dbus_events"] = [l.strip() for l in last_lines]
    
    return stats

# ═══ 4. UNIFIED AUTONOMOUS LAYER ═══
def unified_autonomous_pulse():
    """One complete pulse: OpenFang check → Hands check → System check → Engram save."""
    pulse = {"ts": time.time()}
    
    # Check OpenFang
    of_tools = list_openfang_tools()
    pulse["openfang"] = {"available": len(of_tools) > 0, "tools": len(of_tools)}
    
    # Check system
    pulse["system"] = ubuntu_system_overview()
    
    # Run hands
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"hand_run_all","arguments":{}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_hands.py"],input=req+"\n",capture_output=True,text=True,timeout=60)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    pulse["hands"] = json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except:
        pulse["hands"] = {"error": "timeout"}
    
    # Save to Engram
    if os.path.exists(ENGRAM_BIN):
        summary = f"Unified pulse: OF{'✅' if pulse['openfang']['available'] else '❌'} | RAM:{pulse['system']['ram']}"
        try:
            subprocess.run([ENGRAM_BIN,"save","--title","Unified autonomous pulse",
                          "--content",summary,"--type","system_config","--scope","project"],
                         capture_output=True,text=True,timeout=10)
            pulse["engram"] = True
        except:
            pulse["engram"] = False
    
    return pulse

# ═══ MCP ═══
from fangbridge_mcp_base import MCPBase

class OpenFangBridge(MCPBase):
    """Bridge between OpenFang agents, Python Hands, Engram memory, and Ubuntu system."""
    
    def tool_of_status(self):
        """Check OpenFang daemon status and list tools"""
        tools = list_openfang_tools()
        return {"available": len(tools) > 0, "tools": len(tools), "tool_list": tools}
    
    def tool_of_workflow(self, task="status check"):
        """Run OpenFang + Hands + Engram workflow"""
        return openfang_hand_workflow(task)
    
    def tool_ubuntu_stats(self):
        """Get Ubuntu system overview"""
        return ubuntu_system_overview()
    
    def tool_unified_pulse(self):
        """One complete autonomous pulse (OF + Hands + System + Engram)"""
        return unified_autonomous_pulse()
    
    def tool_of_call(self, tool_name, args="{}"):
        """Call a specific OpenFang MCP tool"""
        import json as j
        try:
            parsed_args = j.loads(args) if isinstance(args, str) else args
        except:
            parsed_args = {}
        return call_openfang(tool_name, parsed_args)

if __name__ == "__main__":
    log("OpenFang↔Hands Bridge ready")
    log(f"OpenFang: {'✅' if list_openfang_tools() else '❌'} | Engram: {'✅' if os.path.exists(ENGRAM_BIN) else '❌'}")
    OpenFangBridge().run()
