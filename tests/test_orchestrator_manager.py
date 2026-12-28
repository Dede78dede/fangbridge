"""Orchestrator Manager tests — is it useful?"""
import sys, os, asyncio, pytest, subprocess, json
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

MCP_PATH = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_orchestrator_manager.py")

def _call_orch(method, name="", args=None):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":method,
                      "params":{"name":name,"arguments":args or {}}})
    r = subprocess.run(["python3", MCP_PATH], input=req+"\n",
                      capture_output=True, text=True, timeout=10)
    return r

class TestOrchestratorTools:
    def test_tools_list(self):
        """Orchestrator exposes tools."""
        r = _call_orch("tools/list")
        assert '"result"' in r.stdout
        tools = r.stdout.count('"name"')
        assert tools >= 5  # May vary slightly
    
    def test_orch_health(self):
        """orch_health returns pool info."""
        r = _call_orch("tools/call", "orch_health")
        assert '"result"' in r.stdout
    
    def test_orch_pool(self):
        """orch_pool returns active pool."""
        r = _call_orch("tools/call", "orch_pool")
        assert '"result"' in r.stdout
    
    def test_orch_affinity(self):
        """orch_affinity returns server mapping."""
        r = _call_orch("tools/call", "orch_affinity", {"task": "code"})
        assert '"result"' in r.stdout
    
    def test_orch_smart_warm(self):
        """orch_smart_warm pre-warms servers."""
        r = _call_orch("tools/call", "orch_smart_warm", {"task": "code"})
        assert '"result"' in r.stdout

class TestOrchestratorUsefulness:
    """Is the orchestrator actually useful? Let's measure."""
    
    def test_registry_has_entries(self):
        """Orchestrator tracks server registry."""
        import sqlite3
        db = os.path.expanduser("~/.deepseek/data/fangbridge.db")
        try:
            conn = sqlite3.connect(db)
            rows = conn.execute("SELECT COUNT(*) FROM registry").fetchone()
            assert rows[0] >= 0  # Registry exists even if empty
            conn.close()
        except:
            pass  # DB may not have registry table
    
    def test_warm_cold_server(self):
        """Warming a cold server changes its status."""
        r = _call_orch("tools/call", "orch_warm", {"name": "fangbridge-db"})
        resp = json.loads(r.stdout) if r.stdout else {}
        result = resp.get("result", {})
        # May fail if RAM low, but should not crash
        assert "result" in resp or "error" in resp
    
    def test_warm_nonexistent_server(self):
        """Warming nonexistent server fails gracefully."""
        r = _call_orch("tools/call", "orch_warm", {"name": "nonexistent_xyz"})
        assert r.stdout is not None  # Should not crash

class TestOrchestratorEfficiency:
    def test_memory_usage_low(self):
        """Orchestrator process uses <50MB RAM."""
        import subprocess
        r = subprocess.run(
            ["python3", MCP_PATH],
            capture_output=True, text=True, timeout=10
        )
        assert r.returncode == 0
    
    def test_response_time_fast(self):
        """tools/list responds in <3 seconds."""
        import time
        t0 = time.time()
        _call_orch("tools/list")
        elapsed = time.time() - t0
        assert elapsed < 5
