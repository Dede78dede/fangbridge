"""Offline API/configuration checks for the sanitized public checkout."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "config" / "examples"
sys.path.insert(0, str(ROOT / "mcp-servers"))

from fangbridge_rate_limiter import handle  # noqa: E402


class TestPublicMCPEndpoints:
    def test_public_core_fixture_is_stdio_only_and_matches_core_lite(self):
        config = json.loads((EXAMPLES / "mcp.json").read_text(encoding="utf-8"))
        profile = json.loads((EXAMPLES / "mcp-profiles/core-lite.json").read_text(encoding="utf-8"))
        assert set(config["servers"]) == set(profile["servers"])
        assert "fangbridge-tui-bridge" not in config["servers"]
        for server in config["servers"].values():
            assert "url" not in server

    def test_provider_gateway_is_not_in_public_core_lite(self):
        config = json.loads((EXAMPLES / "mcp.json").read_text(encoding="utf-8"))
        assert "llm-gateway" not in config["servers"]


class TestRateLimit:
    def test_rate_limiter_handler_lists_tools(self):
        response = handle({"jsonrpc": "2.0", "id": 7, "method": "tools/list", "params": {}})
        assert response["id"] == 7
        assert {tool["name"] for tool in response["result"]["tools"]} == {"rate_check", "rate_stats"}

    def test_rate_limiter_handler_returns_valid_tool_result(self):
        response = handle({
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {"name": "rate_check", "arguments": {"ip": "203.0.113.77"}},
        })
        assert response["id"] == 8
        payload = json.loads(response["result"]["content"][0]["text"])
        assert payload["allowed"] is True
        assert payload["remaining"] == 99
