"""Offline smoke tests for repository-local MCP servers in the critical set."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "mcp-servers"
NETWORK_PROFILE_ENABLED = os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
PROVIDER_PROFILE_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"

_DEFAULT_OFFLINE_SITE = r'''
import os
from pathlib import Path
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    raise RuntimeError("unexpected external/process call in offline MCP test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.accept = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
os.system = _blocked
os.popen = _blocked
for _name in (
    "fork", "forkpty", "execv", "execve", "execl", "execlp", "execle",
    "execlpe", "execvp", "execvpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _blocked)

_real_run = subprocess.run
_root = Path(os.environ["FANGBRIDGE_OFFLINE_MCP_ROOT"]).resolve()
_free = "              total        used        free      shared  buff/cache   available\nMem:          16000        2000       12000          10        2000       14000\nSwap:          2000           0        2000\n"
def _run(argv, *args, **kwargs):
    command = list(argv) if isinstance(argv, (list, tuple)) else str(argv)
    if command == ["free"] or command == ["free", "-m"]:
        return subprocess.CompletedProcess(argv, 0, stdout=_free, stderr="")
    if command == "free -m|grep Mem|awk '{print $7}'":
        return subprocess.CompletedProcess(argv, 0, stdout="2000", stderr="")
    if command == "free -m|grep Swap|awk '{print $3}'":
        return subprocess.CompletedProcess(argv, 0, stdout="0", stderr="")
    if command == "cat /proc/loadavg|awk '{print $1}'":
        return subprocess.CompletedProcess(argv, 0, stdout="0.05", stderr="")
    if (
        isinstance(command, list)
        and len(command) >= 2
        and Path(command[0]).name.startswith("python")
    ):
        script = Path(command[1]).resolve()
        if script.is_relative_to(_root) and script.parent == _root:
            return _real_run(argv, *args, **kwargs)
    raise RuntimeError("unexpected subprocess command in offline MCP test")

subprocess.run = _run
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
try:
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


_PREDICTIVE_OFFLINE_SITE = r'''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    raise RuntimeError("unexpected network/process call in predictive offline test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.accept = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
os.system = _blocked
os.popen = _blocked
for _name in (
    "fork", "forkpty", "execv", "execve", "execl", "execlp", "execle",
    "execlpe", "execvp", "execvpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _blocked)

def _run(argv, *args, **kwargs):
    command = list(argv) if isinstance(argv, (list, tuple)) else [str(argv)]
    if command == ["df", "/"]:
        return subprocess.CompletedProcess(argv, 0, "Filesystem 1K-blocks Used Available Use% Mounted on\nroot 1000000 200000 800000 20% /\n", "")
    if command == ["free", "-m"] or command == ["free"]:
        return subprocess.CompletedProcess(argv, 0, "              total        used        free      shared  buff/cache   available\nMem:          16000        2000       12000          10        2000       14000\n", "")
    raise RuntimeError("unexpected subprocess command in predictive offline test")

subprocess.run = _run
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
try:
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


_BALANCE_STATUS_OFFLINE_SITE = r'''
import os
import socket
import subprocess
import threading
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("unexpected external/process call in balance status test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.accept = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
os.system = _blocked
os.popen = _blocked
for _name in (
    "fork", "forkpty", "execv", "execve", "execl", "execlp", "execle",
    "execlpe", "execvp", "execvpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _blocked)

def _run(argv, *positional, **kwargs):
    command = list(argv) if isinstance(argv, (list, tuple)) else str(argv)
    if command == "free -m|grep Mem|awk '{print $7}'":
        return subprocess.CompletedProcess(argv, 0, stdout="2000", stderr="")
    _blocked("subprocess.run", command)

subprocess.run = _run
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
_real_thread_start = threading.Thread.start
def _thread_start(self):
    target = getattr(self, "_target", None)
    if getattr(target, "__name__", None) == "monitor":
        return None
    return _real_thread_start(self)
threading.Thread.start = _thread_start
try:
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


def _safe_env(home=None):
    env = {
        key: os.environ[key]
        for key in ("PATH", "HOME", "PYTHONDONTWRITEBYTECODE")
        if key in os.environ
    }
    env["PYTHONPATH"] = os.pathsep.join(
        str(path) for path in (ROOT / "src", ROOT / "mcp-servers", ROOT / "hooks")
    )
    if home is not None:
        env["HOME"] = str(home)
    return env


def _rpc_response(server, method, tool=None, args=None, timeout=10, env=None, offline=True):
    if env is None:
        with TemporaryDirectory(prefix="fangbridge-critical-home-") as home:
            safe_env = _safe_env(home)
            if offline:
                bootstrap = Path(home) / ".offline-bootstrap"
                bootstrap.mkdir()
                (bootstrap / "sitecustomize.py").write_text(
                    _DEFAULT_OFFLINE_SITE, encoding="utf-8"
                )
                safe_env["PYTHONPATH"] = os.pathsep.join(
                    (str(bootstrap), safe_env["PYTHONPATH"])
                )
                safe_env["FANGBRIDGE_OFFLINE_MCP_ROOT"] = str(BASE)
            return _rpc_response(
                server, method, tool, args, timeout, safe_env, offline=offline
            )
    params = {} if method == "tools/list" else {"name": tool, "arguments": args or {}}
    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }) + "\n"
    completed = subprocess.run(
        [sys.executable, str(BASE / f"{server}.py")],
        input=request,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env if env is not None else _safe_env(),
        cwd=ROOT,
    )
    assert completed.returncode == 0, f"{server}/{tool or method} exited nonzero"
    responses = []
    for line in completed.stdout.splitlines():
        try:
            response = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(response, dict) and response.get("id") == 1:
            responses.append(response)
    assert len(responses) == 1, f"{server}/{tool or method} emitted {len(responses)} responses with id 1"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    return response


def call_tool(server, tool, args=None, env=None, timeout=10, offline=True):
    response = _rpc_response(
        server, "tools/call", tool, args, timeout, env, offline=offline
    )
    assert "error" not in response, f"{server}/{tool} returned a JSON-RPC error"
    assert "result" in response, f"{server}/{tool} returned no result"
    result = response["result"]
    assert isinstance(result, dict), f"{server}/{tool} result is not an object"
    assert result.get("isError") is not True, f"{server}/{tool} returned an MCP tool error"
    content = result.get("content", []) if isinstance(result, dict) else []
    if content and isinstance(content[0], dict) and "text" in content[0]:
        try:
            payload = json.loads(content[0]["text"])
            return payload
        except json.JSONDecodeError:
            return content[0]["text"]
    return result


def _assert_tool_success(result, tool):
    assert result is not None, f"{tool} returned no result"
    assert not (isinstance(result, dict) and "error" in result), f"{tool} returned a tool error"


@pytest.mark.skipif(
    not PROVIDER_PROFILE_ENABLED,
    reason="llm_gateway_free_status probes provider availability; requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1",
)
def test_hands_token_guardian():
    result = call_tool("fangbridge_hands", "llm_gateway_free_status", offline=False)
    _assert_tool_success(result, "llm_gateway_free_status")


@pytest.mark.slow
@pytest.mark.skipif(
    not NETWORK_PROFILE_ENABLED,
    reason="sentinel_scan inspects local services/network; requires FANGBRIDGE_RUN_NETWORK_INTEGRATION=1",
)
def test_sentinel_scan():
    result = call_tool("fangbridge_sentinel", "sentinel_scan", timeout=60, offline=False)
    _assert_tool_success(result, "sentinel_scan")


def test_predictive_scan(tmp_path):
    home = tmp_path / "home"
    (home / ".deepseek" / "data").mkdir(parents=True)
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(_PREDICTIVE_OFFLINE_SITE, encoding="utf-8")
    env = _safe_env(home)
    env["PYTHONPATH"] = os.pathsep.join((str(bootstrap), env["PYTHONPATH"]))
    result = call_tool("fangbridge_predictive", "predictive_scan", env=env)
    assert result == {
        "disk": {"disk_pct": 20, "trend": "stable", "alert": None, "samples": 1},
        "ram": {"ram_pct": 12, "alert": None},
        "logs": {"scanned": 0, "total_errors": 0, "findings": [], "alert": None},
        "alerts_count": 0,
        "alerts": [],
    }


def test_error_health():
    result = call_tool("fangbridge_error_boundary", "error_health")
    _assert_tool_success(result, "error_health")
    assert "ram_mb" in result or "ram_free_mb" in result


def test_webui_unified_search_escapes_untrusted_html_in_process():
    """Exercise the HTML renderer directly; this does not start a server/listener."""
    from fangbridge.webui.server import _render_unified_search_results

    hostile = '<img src=x onerror="alert(1)"><script>alert(1)</script>'
    response = _render_unified_search_results(
        hostile,
        [{"source": hostile, "content": hostile}],
    )

    expected = '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;'
    html = response.body.decode("utf-8")
    assert response.status_code == 200
    assert html.count(expected) == 2
    assert "<img" not in html
    assert "<script" not in html
    assert "&lt;img" in html
    assert "&lt;script" in html

    normal = _render_unified_search_results(
        "ordinary query", [{"source": "memory", "content": "ordinary result"}]
    )
    normal_html = normal.body.decode("utf-8")
    assert normal.status_code == 200
    assert "[memory]" in normal_html
    assert "ordinary result" in normal_html


def test_a2a_routes():
    result = call_tool("fangbridge_a2a", "a2a_routes")
    _assert_tool_success(result, "a2a_routes")
    assert isinstance(result, list)


def test_breaker_status():
    result = call_tool("fangbridge_circuit_breaker", "breaker_status")
    _assert_tool_success(result, "breaker_status")
    assert isinstance(result, list)


def test_balance_status_uses_synthetic_ram_and_blocks_process_actions(tmp_path):
    home = tmp_path / "home"
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(
        _BALANCE_STATUS_OFFLINE_SITE, encoding="utf-8"
    )
    blocked_log = tmp_path / "blocked.log"
    env = _safe_env(home)
    env["PYTHONPATH"] = os.pathsep.join((str(bootstrap), env["PYTHONPATH"]))
    env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(blocked_log)
    result = call_tool("fangbridge_balance_manager", "balance_status", env=env)
    assert result == {
        "state": "NORMAL",
        "ram_mb": 2000,
        "config": {"pool_max": 8, "ensemble": 3, "chrome": "free"},
        "transitions": 0,
    }
    assert not blocked_log.exists() or blocked_log.read_text(encoding="utf-8") == ""
    _assert_tool_success(result, "balance_status")
    assert "state" in result


def test_chrome_status():
    result = call_tool("fangbridge_chrome_manager", "chrome_status")
    _assert_tool_success(result, "chrome_status")


def test_epistemic_check():
    result = call_tool("fangbridge_epistemic", "epistemic_check", {"query": "what is Python?"})
    _assert_tool_success(result, "epistemic_check")
    assert "answerable" in result


def test_fireforget_list():
    result = call_tool("fangbridge_fireforget", "fire_list")
    _assert_tool_success(result, "fire_list")
    assert isinstance(result, list)


def test_cross_pipelines():
    result = call_tool("fangbridge_cross_level", "cross_pipelines")
    _assert_tool_success(result, "cross_pipelines")
    assert isinstance(result, list)


def test_hotreload_list(tmp_path):
    fixture_servers = tmp_path / ".deepseek" / "mcp-servers"
    fixture_servers.mkdir(parents=True)
    (fixture_servers / "fangbridge_fixture.py").write_text("pass\n", encoding="utf-8")
    env = _safe_env()
    env["HOME"] = str(tmp_path)
    result = call_tool("fangbridge_hotreload", "hotreload_list", env=env)
    _assert_tool_success(result, "hotreload_list")
    assert result == [{"name": "fangbridge_fixture", "lines": 1, "syntax": "OK"}]


def test_edge_detect():
    result = call_tool("fangbridge_edge_mode", "edge_detect")
    _assert_tool_success(result, "edge_detect")
    assert "profile" in result


def test_sandbox_lifecycle_uses_temporary_home_and_removes_sandbox(tmp_path, monkeypatch):
    """Exercise only a harmless local fixture; this is not a security-boundary test."""
    import importlib.util

    home = tmp_path / "sandbox-home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.syspath_prepend(str(BASE))
    spec = importlib.util.spec_from_file_location(
        "fangbridge_sandbox_test_instance", BASE / "fangbridge_sandbox.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    module.rate_check = lambda _client_ip: True
    bounded_calls = []
    real_run_bounded = module.run_bounded

    def guarded_run_bounded(command, *, timeout, cwd):
        bounded_calls.append((command, timeout, cwd))
        assert list(command) == ["python3", str(Path(cwd) / "code.py")]
        assert Path(command[1]).read_text(encoding="utf-8") == "print('hello')"
        assert Path(cwd).is_dir()
        return real_run_bounded(
            command,
            timeout=timeout,
            cwd=cwd,
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )

    module.run_bounded = guarded_run_bounded

    def dispatch(name, arguments, request_id):
        response = module.handle(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == request_id
        assert ("result" in response) != ("error" in response)
        assert "result" in response
        result = response["result"]
        assert result.get("isError") is not True
        return json.loads(result["content"][0]["text"])

    created = dispatch("sandbox_create", {"name": "offline-fixture"}, 1)
    sandbox_id = created["id"]
    sandbox_path = Path(created["path"])
    assert sandbox_path.is_dir()
    executed = dispatch(
        "sandbox_execute",
        {"id": sandbox_id, "code": "print('hello')", "language": "python", "timeout": 5},
        2,
    )
    assert executed == {
        "stdout": "hello\n", "stderr": "", "returncode": 0,
        "language": "python", "timeout_sec": 5,
    }
    assert len(bounded_calls) == 1
    assert bounded_calls[0][1] == 5
    assert Path(bounded_calls[0][2]) == sandbox_path
    destroyed = dispatch("sandbox_destroy", {"id": sandbox_id}, 3)
    assert destroyed == {"destroyed": sandbox_id}
    assert not sandbox_path.exists()
    assert dispatch("sandbox_list", {}, 4) == []
