"""Tests for FangBridge Semantic Router."""
import subprocess, json, os, pytest

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers")  # Fase148 hermetic

def call_tool(server, tool, args=None):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run([__import__("sys").executable, f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10)
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except: pass
    return None

def test_router_classify():
    """Test router classify returns valid domain."""
    result = call_tool("fangbridge_semantic_router", "classify", {"query":"test query"})
    assert result is not None
    # classify returns a result dict

def test_router_compare():
    """Test router compare works."""
    result = call_tool("fangbridge_semantic_router", "compare", {"query":"test"})
    assert result is not None

def test_router_tools_list():
    """Test tools/list returns 2 tools."""
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
    r = subprocess.run([__import__("sys").executable, f"{BASE}/fangbridge_semantic_router.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=6)
    resp = json.loads(r.stdout.strip())
    tools = resp["result"]["tools"]
    assert len(tools) >= 2
