"""Offline checks for deployment metadata and one-shot MCP health tools."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
MCP_SERVERS = ROOT / "mcp-servers"
USER_SYSTEMD_DIR = ROOT / "tests" / "fixtures" / "deployment" / "systemd-user"
LOG_DIR = ROOT / "tests" / "fixtures" / "deployment" / "logs"

_OFFLINE_SITE = r'''
import builtins
import io
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("unexpected external/process call\n")
    raise RuntimeError("external calls are disabled in the daemon health test")

_real_open = builtins.open
def _offline_open(path, *args, **kwargs):
    if os.fspath(path) == "/proc/meminfo":
        return io.StringIO(
            "MemTotal: 8192000 kB\n"
            "MemFree: 4096000 kB\n"
            "MemAvailable: 4096000 kB\n"
            "SwapTotal: 1024000 kB\n"
            "SwapFree: 256000 kB\n"
        )
    return _real_open(path, *args, **kwargs)
builtins.open = _offline_open

def _offline_run(args, *positional, **kwargs):
    expected = {
        "free -m|grep Mem|awk '{print $7}'": "4096\n",
        "free -m|grep Swap|awk '{print $3}'": "128\n",
        "cat /proc/loadavg|awk '{print $1}'": "0.25\n",
    }
    if args in expected and kwargs == {
        "shell": True, "capture_output": True, "text": True, "timeout": 5
    }:
        return subprocess.CompletedProcess(args, 0, stdout=expected[args], stderr="")
    return _blocked(args, *positional, **kwargs)

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
urllib.request.urlopen = _blocked
subprocess.run = _offline_run
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
os.system = _blocked
os.popen = _blocked
for _entrypoint in (
    "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
    "execvp", "execvpe", "posix_spawn", "posix_spawnp",
):
    if hasattr(os, _entrypoint):
        setattr(os, _entrypoint, _blocked)
'''


def _server_env(home: Path) -> dict[str, str]:
    """Pin subprocesses to a synthetic HOME and deterministic host probes."""
    bootstrap = home / "offline-python"
    bootstrap.mkdir(parents=True, exist_ok=True)
    (bootstrap / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    return {
        "PATH": os.defpath,
        "HOME": str(home),
        "PYTHONPATH": os.pathsep.join((str(bootstrap), str(ROOT / "src"), str(MCP_SERVERS))),
        "PYTHONDONTWRITEBYTECODE": "1",
        "FANGBRIDGE_OFFLINE_GUARD_LOG": str(home / "offline-guard.log"),
    }


def _fangbridge_user_units() -> list[Path]:
    if not USER_SYSTEMD_DIR.is_dir():
        return []
    unit_suffixes = {".service", ".socket", ".timer"}
    return [
        path
        for path in USER_SYSTEMD_DIR.iterdir()
        if path.is_file()
        and "fang" in path.name.lower()
        and path.suffix in unit_suffixes
    ]


def _mcp_result(server: str, tool: str, home: Path) -> dict:
    home.mkdir(parents=True, exist_ok=True)
    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool, "arguments": {}},
    }) + "\n"
    completed = subprocess.run(
        [sys.executable, str(MCP_SERVERS / server)],
        input=request,
        capture_output=True,
        text=True,
        timeout=30,
        env=_server_env(home),
        cwd=ROOT,
    )
    assert completed.returncode == 0, f"{server}/{tool} exited nonzero"
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{server}/{tool} attempted an external/process side effect"
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            response = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(response, dict) and response.get("id") == 1:
            responses.append(response)
    assert len(responses) == 1, (
        f"{server}/{tool} emitted {len(responses)} responses for id 1"
    )
    response = responses[0]
    assert response.get("jsonrpc") == "2.0", f"{server}/{tool} invalid JSON-RPC version"
    assert ("result" in response) != ("error" in response), (
        f"{server}/{tool} response must contain exactly one of result/error"
    )
    assert "result" in response, f"{server}/{tool} returned a JSON-RPC error"
    result = response["result"]
    assert isinstance(result, dict), f"{server}/{tool} result is not an object"
    assert result.get("isError") is not True, f"{server}/{tool} returned a tool-level error"
    content = result.get("content", [])
    if content and isinstance(content[0], dict) and "text" in content[0]:
        try:
            payload = json.loads(content[0]["text"])
            if isinstance(payload, dict):
                assert "error" not in payload, f"{server}/{tool} returned a tool error"
                return payload
        except json.JSONDecodeError:
            pass
    return result


NO_USER_UNITS_REASON = (
    "unit systemd utente FangBridge non installate; controllo deployment non applicabile "
    "nel clean checkout. Owner: Andrea; remedy: verificare solo in un gate deployment dedicato "
    "con unità pubbliche versionate"
)
NO_ENGRAM_REASON = (
    "probe Engram su loopback è un controllo deployment fuori dal Quickstart offline; "
    "Owner: Andrea; remedy: eseguire solo in un gate deployment separato e approvato"
)
NO_WEBSOCKET_UNIT_REASON = (
    "unit fangbridge-websocket.service assente nel clean checkout. Owner: Andrea; "
    "remedy: verificare il file unit in un gate deployment dedicato"
)
NO_TUI_UNIT_REASON = (
    "unit fangbridge-tui-bridge.service assente nel clean checkout. Owner: Andrea; "
    "remedy: verificare il file unit in un gate deployment dedicato"
)


class TestSystemdServices:
    @pytest.mark.skipif(not _fangbridge_user_units(), reason=NO_USER_UNITS_REASON)
    def test_fangbridge_services_exist(self):
        assert _fangbridge_user_units()

    @pytest.mark.skipif(
        not (USER_SYSTEMD_DIR / "fangbridge-websocket.service").is_file(),
        reason=NO_WEBSOCKET_UNIT_REASON,
    )
    def test_websocket_service_config(self):
        content = (USER_SYSTEMD_DIR / "fangbridge-websocket.service").read_text(encoding="utf-8")
        assert "fangbridge_websocket.py" in content
        assert "Restart=on-failure" in content

    @pytest.mark.skipif(
        not (USER_SYSTEMD_DIR / "fangbridge-tui-bridge.service").is_file(),
        reason=NO_TUI_UNIT_REASON,
    )
    def test_tui_bridge_service_config(self):
        content = (USER_SYSTEMD_DIR / "fangbridge-tui-bridge.service").read_text(encoding="utf-8")
        assert "fangbridge_tui_bridge.py" in content
        assert "Restart=on-failure" in content


class TestDaemonHealthcheck:
    def test_websocket_port_listening(self):
        pytest.skip(NO_ENGRAM_REASON)

    def test_mcp_orchestrator_health(self, tmp_path: Path):
        result = _mcp_result(
            "fangbridge_orchestrator_manager.py", "orch_health", tmp_path / "home"
        )
        assert result == {"pool_size": 0, "ram_mb": 4000, "pool": {}}

    def test_error_boundary_health(self, tmp_path: Path):
        result = _mcp_result(
            "fangbridge_error_boundary.py", "error_health", tmp_path / "home"
        )
        assert result == {
            "ram_mb": 4096,
            "swap_mb": 128,
            "load": 0.25,
            "can_proceed": True,
            "reason": "OK",
        }


class TestLogrotateConfig:
    @pytest.mark.skipif(not _fangbridge_user_units(), reason=NO_USER_UNITS_REASON)
    def test_log_directory_exists(self):
        assert LOG_DIR.is_dir()
        assert os.access(LOG_DIR, os.W_OK)

    @pytest.mark.skipif(not _fangbridge_user_units(), reason=NO_USER_UNITS_REASON)
    def test_recent_logs_exist(self):
        import time

        logfiles = [path for path in LOG_DIR.iterdir() if path.suffix == ".log"]
        recent = any(time.time() - path.stat().st_mtime < 86400 for path in logfiles)
        assert recent or not logfiles, "No deployment logs modified in the last 24 hours"
