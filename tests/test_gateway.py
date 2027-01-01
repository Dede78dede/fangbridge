"""Direct unit tests for FangBridge Gateway's local routing helpers."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class TestGatewayDirect:
    def test_best_free_returns_name(self):
        """The local selector returns a provider name without making a request."""
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        best = gateway._best_free()
        assert isinstance(best, str)
        assert best in ["gemini", "deepseek"]

    def test_best_free_no_cooldown(self):
        """With no cooldowns, the first free provider remains eligible."""
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        gateway._cooldowns.clear()
        assert gateway._best_free() == "gemini"

    def test_cooldown_check(self):
        """The selector returns a provider when no cooldown is active."""
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        best = gateway._best_free()
        assert best is not None
        assert isinstance(best, str)

    def test_free_provider_selected(self):
        """Gemini is the first free provider in the local selector."""
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert gateway._best_free() == "gemini"


def test_gateway_status_tools_return_exact_stubbed_payloads_offline(tmp_path):
    """Exercise the real MCP dispatch with synthetic status providers only."""
    script = r'''
import json
import os
import runpy
import socket
import subprocess
import sys
import types
import urllib.request

def blocked(*args, **kwargs):
    raise AssertionError("external or nested process call reached by offline status dispatch")

sys.modules["fangbridge_secrets"] = types.ModuleType("fangbridge_secrets")
socket.create_connection = blocked
socket.getaddrinfo = blocked
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
urllib.request.urlopen = blocked
subprocess.run = blocked
subprocess.Popen = blocked
subprocess.call = blocked
subprocess.check_call = blocked
subprocess.check_output = blocked
os.system = blocked
os.popen = blocked
for entrypoint in (
    "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
    "execvp", "execvpe", "posix_spawn", "posix_spawnp",
):
    if hasattr(os, entrypoint):
        setattr(os, entrypoint, blocked)
module = runpy.run_path(sys.argv[1])
state = module["_handle_impl"].__globals__
state["is_online"] = lambda: False
state["free_provider_remaining"] = lambda: {
    "synthetic": {
        "used": 2, "quota": 9, "remaining": 7, "period": "day",
        "exhausted": False, "status": "AVAILABLE", "free": True,
    }
}
state["PROVIDERS"] = {"synthetic-a": {}, "synthetic-b": {}}
state["router_hits"] = 0
state["router_misses"] = 0
state["cache_hits"] = 0
state["cache_misses"] = 0
requests = [
    {"jsonrpc": "2.0", "id": 11, "method": "tools/call",
     "params": {"name": "llm_gateway_status", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 12, "method": "tools/call",
     "params": {"name": "llm_gateway_free_status", "arguments": {}}},
]
print(json.dumps([module["_handle_impl"](request) for request in requests]))
'''
    home = tmp_path / "home"
    home.mkdir()
    env = {
        "PATH": os.defpath,
        "HOME": str(home),
        "PYTHONPATH": os.pathsep.join((str(ROOT / "mcp-servers"), str(ROOT / "src"))),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    completed = subprocess.run(
        [sys.executable, "-c", script, str(ROOT / "mcp-servers" / "llm_gateway.py")],
        capture_output=True,
        text=True,
        timeout=20,
        cwd=ROOT,
        env=env,
    )
    assert completed.returncode == 0, completed.stderr
    responses = json.loads(completed.stdout)
    assert responses == [
        {
            "jsonrpc": "2.0",
            "id": 11,
            "result": {
                "content": [{
                    "type": "text",
                    "text": json.dumps({
                        "online": False,
                        "router": {"hits": 0, "misses": 0, "rate": "0%"},
                        "cache": {"hits": 0, "misses": 0},
                        "providers": 2,
                        "streaming": True,
                    }, indent=2),
                }]
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 12,
            "result": {
                "content": [{
                    "type": "text",
                    "text": json.dumps({
                        "synthetic": {
                            "used": 2, "quota": 9, "remaining": 7, "period": "day",
                            "exhausted": False, "status": "AVAILABLE", "free": True,
                        }
                    }),
                }]
            },
        },
    ]


def test_gateway_tools_list_returns_exact_public_names_offline(tmp_path):
    script = r'''
import json
import http.client
import os
import runpy
import socket
import subprocess
import sys
import types
import urllib.request

def blocked(*args, **kwargs):
    raise AssertionError("external or nested process call reached by tools/list")

sys.modules["fangbridge_secrets"] = types.ModuleType("fangbridge_secrets")
socket.create_connection = blocked
socket.getaddrinfo = blocked
socket.gethostbyname = blocked
socket.gethostbyaddr = blocked
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.socket.bind = blocked
socket.socket.listen = blocked
socket.socket.accept = blocked
socket.socket.send = blocked
socket.socket.sendall = blocked
socket.socket.sendto = blocked
http.client.HTTPConnection.connect = blocked
urllib.request.urlopen = blocked
subprocess.run = blocked
subprocess.Popen = blocked
subprocess.call = blocked
subprocess.check_call = blocked
subprocess.check_output = blocked
os.system = blocked
os.popen = blocked
for entrypoint in (
    "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
    "execvp", "execvpe", "posix_spawn", "posix_spawnp",
):
    if hasattr(os, entrypoint):
        setattr(os, entrypoint, blocked)
module = runpy.run_path(sys.argv[1])
request = {"jsonrpc": "2.0", "id": 21, "method": "tools/list", "params": {}}
print(json.dumps(module["_handle_impl"](request)))
'''
    home = tmp_path / "home"
    home.mkdir()
    completed = subprocess.run(
        [sys.executable, "-c", script, str(ROOT / "mcp-servers" / "llm_gateway.py")],
        capture_output=True,
        text=True,
        timeout=20,
        cwd=ROOT,
        env={
            "PATH": os.defpath,
            "HOME": str(home),
            "PYTHONPATH": os.pathsep.join((str(ROOT / "mcp-servers"), str(ROOT / "src"))),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    assert completed.returncode == 0, completed.stderr
    response = json.loads(completed.stdout)
    assert response.get("jsonrpc") == "2.0" and response.get("id") == 21
    assert set(response) == {"jsonrpc", "id", "result"}, response
    tools = response["result"].get("tools")
    assert isinstance(tools, list)
    names = [tool.get("name") for tool in tools]
    assert names == [
        "llm_gateway_call",
        "llm_gateway_stream",
        "llm_gateway_rate_stats",
        "llm_gateway_free_status",
        "llm_gateway_status",
        "llm_gateway_catalog_audit",
        "llm_gateway_ranking",
    ]
    call_schema = tools[0].get("inputSchema")
    assert call_schema == {
        "type": "object",
        "properties": {
            "prompt": {"type": "string"},
            "provider": {"type": "string"},
            "stream": {"type": "boolean"},
        },
        "required": ["prompt"],
    }
