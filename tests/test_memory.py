"""Tests for FangBridge Memory v7."""
import subprocess, json, os, pytest

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers")  # Fase148 hermetic
import sys, tempfile
_HOME = tempfile.mkdtemp(prefix="fb-memory-test-home-")  # DB temporaneo, mai reale

def call_tool(server, tool, args=None):
    """Helper: call an MCP server tool."""
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run([sys.executable, f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10,
                      env={**os.environ, "HOME": _HOME})
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except: pass
    return None

def test_memory_store():
    """Test storing a memory returns valid id."""
    result = call_tool("fangbridge_memory", "memory_store", {"content":"pytest test memory"})
    assert result is not None, "store returned None"
    assert "id" in result or "stored" in result, f"unexpected keys: {list(result.keys()) if result else 'None'}"

def test_memory_search():
    """Test search returns a list of results."""
    result = call_tool("fangbridge_memory", "memory_search", {"query":"test"})
    assert result is not None, "search returned None"
    assert isinstance(result, list), f"expected list, got {type(result).__name__}"

def test_memory_persist():
    """Test cache persistence."""
    result = call_tool("fangbridge_memory", "memory_persist", {})
    assert result is not None
    assert "persisted" in result or "flushed" in str(result).lower()

def test_memory_stats():
    """Test memory statistics."""
    result = call_tool("fangbridge_memory", "memory_stats", {})
    assert result is not None

def test_memory_consolidate():
    """Test memory consolidation returns valid response."""
    result = call_tool("fangbridge_memory", "memory_consolidate", {})
    assert result is not None
    # Check if any consolidation key exists
    keys = str(result.keys()).lower()
    assert "consolidated" in keys or "hippocampal" in keys
