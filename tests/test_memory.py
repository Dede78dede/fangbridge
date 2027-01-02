"""Tests for FangBridge Memory v7."""
import subprocess, json, os, pytest

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers")  # Fase148 hermetic
import sys
_CREDENTIAL_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "AUTH")

def _offline_server_environment(home):
    """Keep the child process hermetic and unable to inherit provider credentials."""
    env = {
        name: value for name, value in os.environ.items()
        if not any(marker in name.upper() for marker in _CREDENTIAL_ENV_MARKERS)
    }
    env["HOME"] = str(home)
    return env

def call_tool(server, tool, args=None, *, home):
    """Helper: call an MCP server tool."""
    home.mkdir(parents=True, exist_ok=True)
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run([sys.executable, f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10,
                      env=_offline_server_environment(home))
    assert r.returncode == 0, r.stderr[-2000:]
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            continue
        assert isinstance(resp, dict), "MCP server response must be a JSON object"
        assert resp.get("jsonrpc") == "2.0", f"invalid JSON-RPC version: {resp!r}"
        assert resp.get("id") == 1, f"unexpected JSON-RPC id: {resp!r}"
        assert ("result" in resp) != ("error" in resp), f"invalid JSON-RPC envelope: {resp!r}"
        assert "result" in resp, f"MCP server returned JSON-RPC error: {resp['error']!r}"
        result = resp["result"]
        assert not result.get("isError", False), f"MCP tool returned an error result: {result!r}"
        return json.loads(result["content"][0]["text"])
    return None

def test_memory_store(tmp_path):
    """Test storing a memory returns valid id."""
    result = call_tool("fangbridge_memory", "memory_store", {"content":"pytest test memory"}, home=tmp_path / "home")
    assert result is not None, "store returned None"
    assert "id" in result or "stored" in result, f"unexpected keys: {list(result.keys()) if result else 'None'}"

def test_memory_search(tmp_path):
    """Test search returns a list of results."""
    result = call_tool("fangbridge_memory", "memory_search", {"query":"test"}, home=tmp_path / "home")
    assert result is not None, "search returned None"
    assert isinstance(result, list), f"expected list, got {type(result).__name__}"

def test_memory_persist(tmp_path):
    """Test cache persistence."""
    result = call_tool("fangbridge_memory", "memory_persist", {}, home=tmp_path / "home")
    assert result is not None
    assert "persisted" in result or "flushed" in str(result).lower()

def test_memory_stats(tmp_path):
    """Test memory statistics."""
    result = call_tool("fangbridge_memory", "memory_stats", {}, home=tmp_path / "home")
    assert result is not None

def test_memory_consolidate(tmp_path):
    """Test memory consolidation returns valid response."""
    result = call_tool("fangbridge_memory", "memory_consolidate", {}, home=tmp_path / "home")
    assert result is not None
    # Check if any consolidation key exists
    keys = str(result.keys()).lower()
    assert "consolidated" in keys or "hippocampal" in keys
