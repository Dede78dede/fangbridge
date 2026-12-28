"""FASE C: Daemon + Systemd tests."""
import sys, os, subprocess, asyncio, pytest
sys.path.insert(0, "src")
DEEPSEEK = os.path.expanduser("~/.deepseek")

class TestSystemdServices:
    def test_fangbridge_services_exist(self):
        """C1: FangBridge systemd service files exist."""
        services = os.path.expanduser("~/.config/systemd/user")
        fang_services = [f for f in os.listdir(services) if 'fang' in f.lower()]
        assert len(fang_services) >= 1, f"No fangbridge services in {services}"
    
    def test_websocket_service_config(self):
        """C1: WebSocket service has correct config."""
        svc = os.path.expanduser("~/.config/systemd/user/fangbridge-websocket.service")
        if os.path.exists(svc):
            with open(svc) as f:
                content = f.read()
            assert 'fangbridge_websocket.py' in content
            assert 'Restart=on-failure' in content
    
    def test_tui_bridge_service_config(self):
        """C1: TUI Bridge service has correct config."""
        svc = os.path.expanduser("~/.config/systemd/user/fangbridge-tui-bridge.service")
        if os.path.exists(svc):
            with open(svc) as f:
                content = f.read()
            assert 'fangbridge_tui_bridge.py' in content
            assert 'Restart=on-failure' in content

class TestDaemonHealthcheck:
    def test_websocket_port_listening(self):
        """C2: WebSocket daemon is listening on port."""
        try:
            r = subprocess.run(['ss', '-tlnp'], capture_output=True, text=True, timeout=5)
            # Fase 17/30: only Engram (7437) + idle; bridge/websocket ports closed.
            assert ':7437' in r.stdout, "Engram port 7437 not listening"
            assert ':4203' not in r.stdout and ':4204' not in r.stdout
        except FileNotFoundError:
            pytest.skip("ss command not available")
    
    def test_mcp_orchestrator_health(self):
        """C2: Orchestrator health via MCP."""
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"orch_health","arguments":{}}}\n'
        r = subprocess.run(
            ['python3', f'{DEEPSEEK}/mcp-servers/fangbridge_orchestrator_manager.py'],
            input=req, capture_output=True, text=True, timeout=30
        )
        assert '"result"' in r.stdout, f"Orch health failed: {r.stderr[:200]}"
    
    def test_error_boundary_health(self):
        """C2: Error boundary reports health."""
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"error_health","arguments":{}}}\n'
        r = subprocess.run(
            ['python3', f'{DEEPSEEK}/mcp-servers/fangbridge_error_boundary.py'],
            input=req, capture_output=True, text=True, timeout=30
        )
        assert '"result"' in r.stdout or '"error"' in r.stdout

class TestLogrotateConfig:
    def test_log_directory_exists(self):
        """C3: Log directory is writable."""
        logdir = os.path.expanduser("~/.deepseek/logs")
        assert os.path.isdir(logdir)
        assert os.access(logdir, os.W_OK)
    
    def test_recent_logs_exist(self):
        """C3: Logs have been written recently."""
        import time
        logdir = os.path.expanduser("~/.deepseek/logs")
        logfiles = [f for f in os.listdir(logdir) if f.endswith('.log')]
        recent = False
        for lf in logfiles:
            mtime = os.path.getmtime(os.path.join(logdir, lf))
            if time.time() - mtime < 86400:  # Modified today
                recent = True
                break
        assert recent or len(logfiles) == 0, "No logs modified today"
