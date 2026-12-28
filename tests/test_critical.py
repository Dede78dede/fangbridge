"""Tests for FangBridge Hands, Sentinel, Predictive, A2A, Circuit Breaker, Error Boundary, Epistemic, Balance Manager, Chrome Manager, FireForget, Cross Level, HotReload, Edge Mode, Sandbox."""
import subprocess, json, os, pytest, time

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENV = {**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")}

def call_tool(server, tool, args=None, env=None, timeout=10):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run(["python3", f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=timeout, env=env or ENV)
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except: pass
    return None

# ═══ HANDS ═══
def test_hands_token_guardian():
    """Token Guardian Hand monitors free quotas."""
    result = call_tool("fangbridge_hands", "llm_gateway_free_status")
    assert result is not None

# ═══ SENTINEL ═══
@pytest.mark.slow
def test_sentinel_scan():
    """Sentinel deep scan returns results (slow: scans all logs)."""
    result = call_tool("fangbridge_sentinel", "sentinel_scan", timeout=60)
    assert result is not None

# ═══ PREDICTIVE ═══
def test_predictive_scan():
    """Predictive analysis returns forecast."""
    result = call_tool("fangbridge_predictive", "predictive_scan")
    assert result is not None

# ═══ ERROR BOUNDARY ═══
def test_error_health():
    """Error boundary reports health."""
    result = call_tool("fangbridge_error_boundary", "error_health")
    assert result is not None
    assert "ram_mb" in result or "ram_free_mb" in result

# ═══ A2A ═══
def test_a2a_routes():
    """A2A protocol lists available routes."""
    result = call_tool("fangbridge_a2a", "a2a_routes")
    assert result is not None
    assert isinstance(result, list)

# ═══ CIRCUIT BREAKER ═══
def test_breaker_status():
    """Circuit breaker reports status."""
    result = call_tool("fangbridge_circuit_breaker", "breaker_status")
    assert result is not None
    assert isinstance(result, list)

# ═══ BALANCE MANAGER ═══
def test_balance_status():
    """Balance manager reports current state."""
    result = call_tool("fangbridge_balance_manager", "balance_status")
    assert result is not None
    assert "state" in result

# ═══ CHROME MANAGER ═══
def test_chrome_status():
    """Chrome manager reports process state."""
    result = call_tool("fangbridge_chrome_manager", "chrome_status")
    assert result is not None

# ═══ EPISTEMIC ═══
def test_epistemic_check():
    """Epistemic guard checks if query is answerable."""
    result = call_tool("fangbridge_epistemic", "epistemic_check", {"query":"what is Python?"})
    assert result is not None
    assert "answerable" in result

# ═══ FIRE-FORGET ═══
def test_fireforget_list():
    """Fire-and-forget lists tasks."""
    result = call_tool("fangbridge_fireforget", "fire_list")
    assert result is not None
    assert isinstance(result, list)

# ═══ CROSS LEVEL ═══
def test_cross_pipelines():
    """Cross-level integration lists pipelines."""
    result = call_tool("fangbridge_cross_level", "cross_pipelines")
    assert result is not None
    assert isinstance(result, list)

# ═══ HOT RELOAD ═══
def test_hotreload_list():
    """Hot reload lists all servers."""
    result = call_tool("fangbridge_hotreload", "hotreload_list")
    assert result is not None
    assert isinstance(result, list)

# ═══ EDGE MODE ═══
def test_edge_detect():
    """Edge mode detects current profile."""
    result = call_tool("fangbridge_edge_mode", "edge_detect")
    assert result is not None
    assert "profile" in result

# ═══ SANDBOX ═══
def test_sandbox_lifecycle():
    """Sandbox create, execute, destroy."""
    sb = call_tool("fangbridge_sandbox", "sandbox_create", {"name":"test_sb"})
    assert sb is not None
    sid = sb.get("id")
    if sid:
        exec_result = call_tool("fangbridge_sandbox", "sandbox_execute",
                               {"id":sid, "code":"print('hello')", "language":"python"})
        assert exec_result is not None
        destroy = call_tool("fangbridge_sandbox", "sandbox_destroy", {"id":sid})
        assert destroy is not None
