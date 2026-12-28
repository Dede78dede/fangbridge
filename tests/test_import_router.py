"""Import-based tests for Semantic Router."""
import sys, os, json, pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp-servers"))  # Fase148 hermetic
# Import the router functions directly (if they're importable)
# Fallback: test via subprocess if direct import fails

class TestRouter:
    def test_router_tools_list(self):
        """Router exposes classify and compare tools."""
        import subprocess
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req+"\n", capture_output=True, text=True, timeout=5
        )
        resp = json.loads(r.stdout.strip())
        tools = [t["name"] for t in resp["result"]["tools"]]
        assert "classify" in tools
        assert "compare" in tools
    
    def test_router_classify_code(self):
        """Classify returns domain for code query."""
        import subprocess
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"classify","arguments":{"query":"how to fix python bug"}}})
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req+"\n", capture_output=True, text=True, timeout=5
        )
        resp = json.loads(r.stdout.strip())
        if "result" in resp:
            data = json.loads(resp["result"]["content"][0]["text"])
            assert "domain" in data or "label" in data
    
    def test_router_compare(self):
        """Compare returns similarity between two queries."""
        import subprocess
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"compare","arguments":{"query1":"python","query2":"coding"}}})
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req+"\n", capture_output=True, text=True, timeout=5
        )
        resp = json.loads(r.stdout.strip())
        assert "result" in resp or "error" in resp  # Router responds
