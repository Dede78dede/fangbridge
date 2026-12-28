"""Tests for remaining FangBridge servers — batch 2 (external + dashboard)."""
import subprocess, json, os, pytest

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

def test_ssh_remote():
    result = call_tool("fangbridge_ssh_remote", "ssh_ls", {"path":"."})
    assert result is not None

def test_cli_orchestrator_detect():
    result = call_tool("fangbridge_cli_orchestrator", "cli_detect")
    assert result is not None

def test_mcp_generator_scaffold():
    result = call_tool("fangbridge_mcp_generator", "mcp_scaffold", {"name":"test_server"})
    assert result is not None

def test_rate_limiter_check():
    result = call_tool("fangbridge_rate_limiter", "rate_check", {"ip":"127.0.0.1"})
    assert result is not None

def test_auth_verify():
    result = call_tool("fangbridge_auth", "auth_verify", {"token":"invalid"})
    assert result is not None

def test_dashboard_stato():
    # Fase 30: dashboard is an HTTP daemon (port 4203), not an MCP stdio
    # server; import must be side-effect free and expose PORT/main.
    import importlib.util
    spec = importlib.util.spec_from_file_location("fangbridge_dashboard", f"{BASE}/fangbridge_dashboard.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.PORT == 4203 and callable(mod.main)

def test_db_status():
    result = call_tool("fangbridge_db", "db_status")
    assert result is not None

def test_embed_wasm():
    result = call_tool("fangbridge_embed_wasm", "embed", {"text":"hello"})
    assert result is not None

def test_prompt_optimizer():
    result = call_tool("fangbridge_prompt_optimizer", "prompt_token_count", {"prompt":"hello"})
    assert result is not None

def test_os_diag():
    result = call_tool("fangbridge_os", "os_network_status")
    assert result is not None

def test_dbus_bridge():
    result = call_tool("fangbridge_dbus_bridge", "dbus_call", {"method":"org.freedesktop.DBus.ListNames"})
    assert result is not None
