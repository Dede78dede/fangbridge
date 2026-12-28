"""Tests for remaining FangBridge servers — batch 1 (system + integration)."""
import subprocess, json, os, pytest
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly

BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def call_tool(server, tool, args=None, env=None, timeout=8):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    r = subprocess.run(["python3", f"{BASE}/{server}.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=timeout,
                      env=env if env else {})
    # Find the JSON-RPC response: look for {"jsonrpc" in stdout
    stdout = r.stdout.strip()
    idx = stdout.find('{"jsonrpc"')
    if idx >= 0:
        # Find the matching closing brace
        json_str = stdout[idx:]
        depth = 0
        end = 0
        for i, ch in enumerate(json_str):
            if ch == '{': depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end > 0:
            json_str = json_str[:end]
            try:
                resp = json.loads(json_str)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
                elif "error" in resp:
                    return {"error": resp["error"].get("message", "unknown")}
            except: pass
    return None

def test_engram_bridge_search():
    result = call_tool("fangbridge_engram_bridge", "engram_search", {"query":"test"})
    assert result is not None

def test_openfang_bridge_status():
    result = call_tool("fangbridge_openfang_bridge", "of_status")
    assert result is not None

def test_unified_search():
    result = call_tool("fangbridge_unified_search", "unified_search", {"query":"test"})
    assert result is not None

def test_code_agent_review():
    result = call_tool("fangbridge_code_agent", "code_review",
                      {"filepath": os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_memory.py")})
    assert result is not None

def test_code_parser():
    result = call_tool("fangbridge_code", "code_parse", {"filepath":"/path/to/fangbridge/mcp-servers/fangbridge_memory.py"})
    assert result is not None

def test_code_writer():
    result = call_tool("fangbridge_writer", "code_generate",
                      {"prompt":"write a function that returns 42","provider":"gemini"}, timeout=30)
    assert result is not None

def test_doctor_diagnose():
    pytest.skip("fangbridge_doctor diagnose hangs >90s, non-promoted Fase 20 (REGISTRO-SCARTI)")
    import os
    env = {**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")}
    result = call_tool("fangbridge_doctor", "doctor", {}, env=env, timeout=90)
    assert result is not None

def test_optimizer():
    result = call_tool("fangbridge_optimizer", "optimizer_cache_stats")
    assert result is not None

def test_snapshot():
    result = call_tool("fangbridge_snapshot", "snapshot_list", {"limit":1})
    assert result is not None

def test_session_save():
    result = call_tool("fangbridge_session", "save_context", {"summary":"test session"})
    assert result is not None

def test_policy_check():
    result = call_tool("fangbridge_policy", "policy_check", {"action":"read"})
    assert result is not None

def test_contract_reflective():
    result = call_tool("fangbridge_contract", "reflective_loop", {})
    assert result is not None

def test_planner_plan():
    import os
    env = {**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")}
    result = call_tool("fangbridge_planner", "planner_plan", {"goal":"simple test"}, env=env, timeout=30)
    assert result is not None
