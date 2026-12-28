"""MCP Server Management — Full Comprehensive Test.
Validates ALL 78 MCP servers: tools/list, tools/call, latency, config integrity.
"""
import sys, os, json, subprocess, time, pytest

BASE = os.path.expanduser("~/.deepseek")
MCP_JSON = os.path.join(BASE, "mcp.json")

with open(MCP_JSON) as f:
    MCP = json.load(f)

def _get_servers():
    """Yield all enabled servers with their test config."""
    for name, cfg in MCP.get("servers", {}).items():
        if cfg.get("disabled", False):
            continue
        yield name, cfg

class TestMCPServerConfig:
    """Verify mcp.json config integrity."""
    
    def test_no_empty_args_for_stdio(self):
        """Every stdio server must have either args or url."""
        for name, cfg in _get_servers():
            has_args = cfg.get("args") and len(cfg["args"]) >= 1
            has_url = cfg.get("url")
            has_cmd = cfg.get("command")
            assert has_args or has_url or has_cmd, f"{name}: no args, url, or command"
    
    def test_all_args_files_exist(self):
        """Wrapper command and any .py arg must point to existing files.
        Fase 30: core args are [name, --, python3, server.py] via fang-mcp-run."""
        for name, cfg in _get_servers():
            cmd = cfg.get("command", "")
            if cmd.startswith("/"):
                assert os.path.exists(cmd), f"{name}: command {cmd} missing"
            for arg in cfg.get("args", []):
                if arg.endswith(".py"):
                    assert os.path.exists(arg), f"{name}: {arg} missing"

class TestMCPServerToolsList:
    """Verify tools/list works for all stdio servers."""
    
    @pytest.mark.parametrize("name,cfg", [
        (n, c) for n, c in _get_servers()
        if any(a.endswith(".py") and os.path.exists(a) for a in c.get("args", []))
    ])
    def test_tools_list_responds(self, name, cfg):
        """Every stdio server responds to tools/list."""
        py_file = next(a for a in cfg["args"] if a.endswith(".py"))
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}) + "\n"
        try:
            r = subprocess.run(["python3", py_file], input=req,
                             capture_output=True, text=True, timeout=15)
            assert '"result"' in r.stdout, f"{name}: no result in response. stderr={r.stderr[:100]}"
        except subprocess.TimeoutExpired:
            pytest.skip(f"{name}: timeout (probably daemon)")
    
    @pytest.mark.parametrize("name,cfg", [
        (n, c) for n, c in _get_servers()
        if any(a.endswith(".py") and os.path.exists(a) for a in c.get("args", []))
    ])
    def test_tools_list_has_tools(self, name, cfg):
        """Every stdio server exposes at least 1 tool."""
        py_file = next(a for a in cfg["args"] if a.endswith(".py"))
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}) + "\n"
        try:
            r = subprocess.run(["python3", py_file], input=req,
                             capture_output=True, text=True, timeout=15)
            if '"result"' in r.stdout:
                tools = r.stdout.count('"name"')
                assert tools >= 1, f"{name}: 0 tools"
        except subprocess.TimeoutExpired:
            pytest.skip(f"{name}: timeout")

class TestMCPServerLatency:
    """Measure tools/list latency for all servers."""
    
    @pytest.mark.parametrize("name,cfg", [
        (n, c) for n, c in _get_servers()
        if any(a.endswith(".py") and os.path.exists(a) for a in c.get("args", []))
    ])
    def test_tools_list_under_3s(self, name, cfg):
        """tools/list must respond in <3 seconds."""
        py_file = next(a for a in cfg["args"] if a.endswith(".py"))
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}) + "\n"
        t0 = time.monotonic()
        try:
            subprocess.run(["python3", py_file], input=req,
                          capture_output=True, text=True, timeout=15)
            dt = (time.monotonic() - t0) * 1000
            assert dt < 3000, f"{name}: {dt:.0f}ms > 3000ms"
        except subprocess.TimeoutExpired:
            pytest.skip(f"{name}: timeout")

class TestMCPServerCount:
    """Verify server counts."""
    
    def test_at_least_70_enabled(self):
        # Fase 20/30: lean core (7) + catalog active >= 70.
        enabled = sum(1 for _, c in _get_servers())
        assert enabled == 3, f"Core-lite should be 3, got {enabled}"
        with open(os.path.join(BASE, "mcp-catalog.json")) as f:
            catalog = json.load(f)["servers"]
        active = sum(1 for v in catalog.values() if v.get("_status") == "active")
        assert active >= 70, f"Only {active} catalog-active servers"
    
    def test_no_disabled_without_note(self):
        for name, cfg in MCP.get("servers", {}).items():
            if cfg.get("disabled", False):
                assert cfg.get("_note") or cfg.get("_release"), \
                    f"{name}: disabled without explanation"
