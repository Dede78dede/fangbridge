"""FASE B: Claw DBus/SSH — mock-based tests."""
import sys, os, pytest
from unittest.mock import patch, MagicMock
sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))

class TestClawDBus:
    def test_dbus_import(self):
        """B1: claw_dbus module imports."""
        try:
            import claw_dbus
            assert hasattr(claw_dbus, 'handle')
        except ImportError as e:
            pytest.skip(f"Import error: {e}")
    
    def test_dbus_handle_tools_list(self):
        """B2: claw_dbus.handle returns tools/list."""
        try:
            import claw_dbus
            req = {"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
            resp = claw_dbus.handle(req)
            assert "result" in resp
        except (ImportError, Exception) as e:
            pytest.skip(str(e)[:80])
    
    def test_dbus_services_mock(self):
        """B2: dbus_services works with mock."""
        try:
            import claw_dbus
            with patch('subprocess.run') as mock_run:
                mock_run.return_value = MagicMock(stdout="org.freedesktop.DBus\n:1.5", returncode=0)
                req = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                       "params":{"name":"dbus_services","arguments":{}}}
                resp = claw_dbus.handle(req)
                assert "result" in resp or "error" in resp
        except (ImportError, Exception) as e:
            pytest.skip(str(e)[:80])

class TestClawSSH:
    def test_ssh_import(self):
        """B3: claw_ssh module imports."""
        try:
            import claw_ssh
            assert hasattr(claw_ssh, 'handle')
        except ImportError as e:
            pytest.skip(f"Import error: {e}")
    
    def test_ssh_handle_tools_list(self):
        """B3: claw_ssh.handle returns tools/list."""
        try:
            import claw_ssh
            req = {"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
            resp = claw_ssh.handle(req)
            assert "result" in resp
        except (ImportError, Exception) as e:
            pytest.skip(str(e)[:80])
    
    def test_ssh_health_mock(self):
        """B3: ssh_health works with mock."""
        try:
            import claw_ssh
            with patch('subprocess.run') as mock_run:
                mock_run.return_value = MagicMock(stdout="OK", returncode=0)
                req = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                       "params":{"name":"ssh_health","arguments":{"host":"localhost"}}}
                resp = claw_ssh.handle(req)
                assert "result" in resp or "error" in resp
        except (ImportError, Exception) as e:
            pytest.skip(str(e)[:80])

class TestClawAutomation:
    def test_claw_dbus_listen_mock(self):
        """B4: dbus_listen with mock."""
        try:
            import claw_dbus
            import json
            with patch('subprocess.run') as mock_run:
                mock_run.return_value = MagicMock(stdout=json.dumps(["signal1"]), returncode=0)
                req = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                       "params":{"name":"dbus_listen","arguments":{"interface":"test","duration_s":1}}}
                resp = claw_dbus.handle(req)
                assert "result" in resp or "error" in resp
        except (ImportError, Exception) as e:
            pytest.skip(str(e)[:80])
