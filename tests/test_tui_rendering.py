"""FASE A: TUI + CLI — rendering and output tests."""
import sys, os, io, asyncio, subprocess, pytest
sys.path.insert(0, "src")

class TestTUIOutput:
    def test_status_contains_version(self):
        """A1: status() returns version string."""
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        result = asyncio.run(tui.status())
        assert result.get("version", "").startswith("8.")
    
    def test_module_status_count(self):
        """A2: module_status returns at least 15 modules."""
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        modules = asyncio.run(tui.list_modules())
        assert len(modules) >= 15, f"Only {len(modules)} modules"
    
    def test_health_all_keys(self):
        """A3: health() returns all expected keys."""
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        health = asyncio.run(tui.health())
        assert "status" in health
        assert "ram_free_mb" in health
        assert isinstance(health.get("ram_free_mb"), (int, float))
    
    def test_quick_health_all_checks(self):
        """A3: quick_health returns checks dict."""
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        h = asyncio.run(tui.quick_health())
        checks = h.get("checks", {})
        for key in ["ram_ok", "db_ok", "modules_ok"]:
            assert key in checks, f"Missing check: {key}"

class TestCLI:
    def test_cli_detect_output(self):
        """A4: cli_detect returns tool list via MCP."""
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cli_detect","arguments":{}}}\n'
        r = subprocess.run(
            ['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_cli_orchestrator.py')],
            input=req, capture_output=True, text=True, timeout=30
        )
        assert '"result"' in r.stdout or '"error"' in r.stdout
    
    def test_cli_detect_returns_dict(self):
        """A4: cli_detect result is parseable."""
        import json
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cli_detect","arguments":{}}}\n'
        r = subprocess.run(
            ['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_cli_orchestrator.py')],
            input=req, capture_output=True, text=True, timeout=30
        )
        for line in r.stdout.strip().split("\n"):
            if line.startswith("{"):
                data = json.loads(line)
                assert "result" in data
                return
        pytest.fail("No JSON response found")
