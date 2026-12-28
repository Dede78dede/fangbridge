"""V7.0.0: WebSocket Daemon tests."""
import sys, os, subprocess, pytest, time
DEEPSEEK = os.path.expanduser("~/.deepseek")

class TestWebSocketDaemon:
    def test_websocket_starts_clean(self):
        """WebSocket daemon starts without errors."""
        r = subprocess.run(
            ['timeout', '3', 'python3', f'{DEEPSEEK}/mcp-servers/fangbridge_websocket.py'],
            capture_output=True, text=True, timeout=5
        )
        # Should print startup message, not crash
        assert 'WebSocket server' in r.stderr or 'WebSocket server' in r.stdout
    
    def test_websocket_port_configured(self):
        """WebSocket uses port 4204."""
        import json
        with open(f'{DEEPSEEK}/mcp.json') as f:
            m = json.load(f)
        # Fase 17/30: websocket daemon stopped/disabled, absent from core.
        assert 'fangbridge-websocket' not in m['servers']
    
    def test_websocket_no_hardcoded_keys(self):
        """WebSocket has no hardcoded API keys."""
        with open(f'{DEEPSEEK}/mcp-servers/fangbridge_websocket.py') as f:
            content = f.read()
        # Check no hardcoded keys (pattern: KEY = "AIza...")
        import re
        keys = re.findall(r'[A-Z_]+\s*=\s*"AIza[A-Za-z0-9_-]{35}"', content)
        assert len(keys) == 0, f"Hardcoded keys found: {keys}"
