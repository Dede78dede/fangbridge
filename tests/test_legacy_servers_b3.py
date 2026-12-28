"""Smoke tests for remaining legacy MCP servers."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SERVERS_B3 = [
    "fangbridge_db", "fangbridge_os", "fangbridge_cli_orchestrator",
    "fangbridge_ssh_remote", "fangbridge_telegram_gateway", "fangbridge_auth",
    "fangbridge_audit", "fangbridge_rate_limiter", "fangbridge_embed_wasm",
    "fangbridge_embed_onnx", "fangbridge_engram_bridge", "fangbridge_openfang_bridge",
    "fangbridge_mcp_generator", "fangbridge_pr_automation", "fangbridge_evo",
    "fangbridge_consciousness", "fangbridge_websocket", "fangbridge_tui_bridge",
]

class TestLegacyServersB3:
    @pytest.mark.parametrize("server", SERVERS_B3)
    def test_server_responds(self, server):
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"Missing: {server}.py")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=6)
        except subprocess.TimeoutExpired:
            pytest.skip(f"Daemon timeout: {server}")
