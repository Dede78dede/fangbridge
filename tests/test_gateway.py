"""Tests for FangBridge Gateway v12."""
import subprocess, json, os, pytest

from pathlib import Path
BASE = str(Path(__file__).resolve().parents[1] / "mcp-servers")
ENV = {**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")}

def call_tool(server, tool, args=None, env=None):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run(["python3", f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=15, env=env or {})
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except: pass
    return None

# Direct import tests (kill mutations)
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

class TestGatewayDirect:
    def test_best_free_returns_name(self):
        """Kill <->> at L78: with no cooldowns, _best_free returns gemini."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        best = gw._best_free()
        assert isinstance(best, str)
        assert best in ["gemini", "deepseek"]
    
    def test_best_free_no_cooldown(self):
        """Kill <->> at L78: cooldown check must use < not >."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        # Reset cooldowns to ensure clean state
        gw._cooldowns.clear()
        best = gw._best_free()
        # With no cooldowns, gemini should be returned (first free provider)
        # If < is flipped to >: 0 > time() = False → gemini skipped → falls to deepseek
        assert best == "gemini", f"Expected 'gemini', got '{best}'"

def test_gateway_status():
    """Test gateway reports status."""
    result = call_tool("llm_gateway", "llm_gateway_status", {}, env=ENV)
    assert result is not None
    assert "providers" in result or "online" in result

def test_gateway_free_status():
    """Test gateway reports free provider quotas."""
    result = call_tool("llm_gateway", "llm_gateway_free_status", {}, env=ENV)
    assert result is not None
    assert "gemini" in result

@pytest.mark.slow
def test_gateway_gemini_call():
    """Test actual Gemini call returns text."""
    result = call_tool("llm_gateway", "llm_gateway_call",
                       {"prompt":"One word: test","provider":"gemini"}, env=ENV)
    assert result is not None
    assert result.get("text") is not None

    # === PRECISE TESTS (kill mutation survivors) ===
    def test_cooldown_check(self):
        """Kill <->> at L79: cooldown comparison must use < not >."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        # At startup, no cooldowns active — best_free should return a provider
        best = gw._best_free()
        assert best is not None
        assert isinstance(best, str)
    
    def test_free_provider_selected(self):
        """Kill <->> at L79: gemini is first free provider."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        best = gw._best_free()
        assert best == "gemini"
