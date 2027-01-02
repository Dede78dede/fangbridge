"""Static checks for the legacy WebSocket daemon; startup is deployment-only."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEBSOCKET_SERVER = ROOT / "mcp-servers" / "fangbridge_websocket.py"
MCP_CONFIG = ROOT / "config" / "examples" / "mcp.json"
WEBSOCKET_STARTUP_SKIP_REASON = (
    "startup WebSocket è un controllo deployment-only e binderebbe il listener reale su 4204; "
    "la Quickstart pubblica non avvia servizi. Owner: Andrea; remedy: verificare lo startup "
    "solo in un gate deployment dedicato e approvato"
)


class TestWebSocketDaemon:
    @pytest.mark.skip(reason=WEBSOCKET_STARTUP_SKIP_REASON)
    def test_websocket_starts_clean(self):
        """Startup integration deliberately does not launch a persistent listener."""
        pass

    def test_websocket_port_configured(self):
        """The public example keeps the legacy WebSocket daemon disabled."""
        with MCP_CONFIG.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
        assert "fangbridge-websocket" not in config["servers"]

    def test_websocket_no_hardcoded_keys(self):
        """The WebSocket source contains no hardcoded Google API keys."""
        content = WEBSOCKET_SERVER.read_text(encoding="utf-8")
        keys = re.findall(r'[A-Z_]+\s*=\s*"AIza[A-Za-z0-9_-]{35}"', content)
        assert not keys, "Hardcoded keys found in WebSocket source"
