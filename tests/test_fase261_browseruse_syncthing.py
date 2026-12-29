"""Fase261 BrowserUse sandbox wiring + Syncthing opener negatives.

Hermetic: egress proxy on a tmp unix socket with mock resolver/
connector/LLM transport; no external network, no LLM, no key.
Real bwrap negatives were demonstrated on local-host (doc261), not in CI.
"""
import json
import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))

import fangbridge_android as android  # noqa: E402
from fangbridge import browseruse_sandbox as sandbox  # noqa: E402
from fangbridge import external_tools_shadow as ext  # noqa: E402


# ------------------------------------------------------------ domains
def test_validate_domain_and_allowlist():
    assert sandbox.validate_domain("Example.COM.") == "example.com"
    for bad in ("localhost", "x.local", "x.internal", "127.0.0.1",
                "10.0.0.1", "-bad.com", "bad_domain.com", "", "com",
                "a" * 64 + ".com"):
        with pytest.raises(sandbox.GuardError):
            sandbox.validate_domain(bad)
    allowed = ("example.com",)
    assert sandbox.domain_allowed("example.com", allowed)
    assert sandbox.domain_allowed("sub.example.com", allowed)
    assert not sandbox.domain_allowed("badexample.com", allowed)
    assert not sandbox.domain_allowed("example.com.evil.net", allowed)
    assert not sandbox.domain_allowed("example.com", ())


def test_resolve_global_rejects_any_non_global():
    ok = sandbox.resolve_global(
        "example.com", resolver=lambda h: ["93.184.216.34"])
    assert ok == ["93.184.216.34"]
    for answers in (["127.0.0.1"], ["10.0.0.5"], ["192.168.1.1"],
                    ["169.254.169.254"], ["100.64.0.1"],
                    ["93.184.216.34", "127.0.0.1"], []):
        with pytest.raises(sandbox.GuardError):
            sandbox.resolve_global("example.com",
                                   resolver=lambda h, a=answers: a)
    with pytest.raises(sandbox.GuardError):
        sandbox.resolve_global("127.0.0.1")


def test_sandbox_env_dummy_only_and_argv_shape(tmp_path):
    env = sandbox.sandbox_env("dummy-test")
    sandbox.assert_env_clean(env, "dummy-test")
    assert env["HOME"] == "/job/home"
    with pytest.raises(sandbox.GuardError):
        sandbox.assert_env_clean({"OPENAI_API_KEY": "real-value"},
                                 "dummy-test")
    cfg = sandbox.SandboxConfig(allowed_domains=("example.com",))
    argv = sandbox.build_bwrap_argv(cfg, tmp_path, "dummy-test",
                                    ["/bin/true"])
    assert "--unshare-all" in argv and "--clearenv" in argv
    assert "--cap-drop" in argv
    # Host source paths (venv) appear in argv; bind *destinations*
    # inside the sandbox must never be home/repo/secrets.
    dests = [argv[i + 2] for i, a in enumerate(argv)
             if a in ("--ro-bind", "--bind")]
    assert dests and all(not d.startswith("/home/operator")
                         and ".deepseek" not in d
                         and "secret" not in d for d in dests)
    assert "/opt/browseruse-venv" in dests and "/job" in dests
    systemd = sandbox.build_systemd_argv(cfg, "unit.scope", argv)
    assert any(a.startswith("MemoryMax=") for a in systemd)
    assert any(a.startswith("TasksMax=") for a in systemd)


# --------------------------------------------------------- egress proxy
def _ask(sock_path, request: bytes) -> str:
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(5)
    client.connect(str(sock_path))
    client.sendall(request)
    data = client.recv(8192).decode("iso-8859-1")
    client.close()
    return data


@pytest.fixture()
def proxy(tmp_path):
    cfg = sandbox.SandboxConfig(allowed_domains=("example.com",))
    server = sandbox.EgressProxy(
        cfg, resolver=lambda h: ["93.184.216.34"],
        connector=lambda ip, port, host: (_ for _ in ()).throw(
            OSError("mock connector must not be reached")))
    path = tmp_path / "proxy.sock"
    server.start(path)
    yield server, path
    server.stop()


def test_egress_proxy_negatives(proxy):
    server, path = proxy
    cases = [
        b"CONNECT evil.example.net:443 HTTP/1.1\r\n\r\n",
        b"CONNECT example.com:80 HTTP/1.1\r\n\r\n",
        b"CONNECT localhost:443 HTTP/1.1\r\n\r\n",
        b"CONNECT 127.0.0.1:443 HTTP/1.1\r\n\r\n",
        b"GET http://example.com/ HTTP/1.1\r\n\r\n",
        b"POST /v1/chat/completions HTTP/1.1\r\n"
        b"Content-Length: 2\r\n\r\n{}",
        b"POST /other HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}",
    ]
    for req in cases:
        assert "403" in _ask(path, req).splitlines()[0], req
    assert server.events
    assert all(e["decision"] == "rejected" for e in server.events)


def test_egress_proxy_connect_allowlisted_mock_relay(tmp_path):
    upstream_client, upstream_server = socket.socketpair()
    cfg = sandbox.SandboxConfig(allowed_domains=("example.com",))
    seen = {}

    def connector(ip, port, host):
        seen.update(ip=ip, port=port, host=host)
        return upstream_client

    server = sandbox.EgressProxy(
        cfg, resolver=lambda h: ["93.184.216.34"], connector=connector)
    path = tmp_path / "proxy.sock"
    server.start(path)
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(5)
        client.connect(str(path))
        client.sendall(b"CONNECT sub.example.com:443 HTTP/1.1\r\n\r\n")
        assert "200" in client.recv(4096).decode().splitlines()[0]
        client.sendall(b"ping-bytes")
        assert upstream_server.recv(4096) == b"ping-bytes"
        upstream_server.sendall(b"pong-bytes")
        assert client.recv(4096) == b"pong-bytes"
        client.close()
    finally:
        server.stop()
        upstream_server.close()
    # Connected to the validated/pinned IP, never re-resolved by name.
    assert seen == {"ip": "93.184.216.34", "port": 443,
                    "host": "sub.example.com"}


def test_egress_proxy_llm_gate_and_host_side_key(tmp_path):
    calls = []

    def transport(upstream, body, headers):
        calls.append((upstream, body, headers))
        return 200, {"content-type": "application/json"}, \
            b'{"ok": true}'

    llm = sandbox.LlmUpstream(
        base_url="https://llm.example.com/v1",
        api_key="host-only-canary", allowed_models=("model-a",),
        max_requests=1)
    cfg = sandbox.SandboxConfig(allowed_domains=("example.com",),
                                llm=llm)
    server = sandbox.EgressProxy(cfg, llm_transport=transport)
    path = tmp_path / "proxy.sock"
    server.start(path)
    body = json.dumps({"model": "model-a", "messages": []}).encode()
    try:
        def post(token, payload):
            return _ask(path, b"POST /v1/chat/completions HTTP/1.1\r\n"
                        b"Authorization: Bearer " + token.encode() +
                        b"\r\nContent-Length: " +
                        str(len(payload)).encode() + b"\r\n\r\n" + payload)
        assert "403" in post("wrong-dummy", body).splitlines()[0]
        bad_model = json.dumps({"model": "model-b"}).encode()
        assert "403" in post(server.dummy_token,
                             bad_model).splitlines()[0]
        assert calls == []
        resp = post(server.dummy_token, body)
        assert "200" in resp.splitlines()[0]
        assert "host-only-canary" not in resp
        assert calls[0][2]["Authorization"] == \
            "Bearer host-only-canary"  # injected host-side only
        # Request cap: second allowed-model call is refused.
        assert "429" in post(server.dummy_token, body).splitlines()[0]
    finally:
        server.stop()
    assert "host-only-canary" not in json.dumps(server.events)


# ------------------------------------------------------------- gate run
def test_agent_blocked_without_allowlist_or_llm(monkeypatch):
    runs = []
    monkeypatch.setattr(sandbox, "run_sandboxed",
                        lambda *a, **k: runs.append(a) or {})
    out = sandbox.run_browseruse_agent("task", allowed_domains=(),
                                       llm=None)
    assert out["status"] == "blocked"
    assert "allowed_domains" in out["detail"]
    assert "llm_upstream" in out["detail"]
    out = sandbox.run_browseruse_agent(
        "task", allowed_domains=("example.com",), llm=None)
    assert out["status"] == "blocked"
    assert "llm_upstream" in out["detail"]
    llm = sandbox.LlmUpstream(base_url="https://llm.example.com",
                              api_key="k", allowed_models=("m",))
    out = sandbox.run_browseruse_agent(
        "task", allowed_domains=("example.com",), llm=llm, model="x")
    assert out["status"] == "blocked"
    assert "model_allowlist" in out["detail"]
    assert runs == []  # nothing executed in any blocked branch


def test_runner_wiring_blocked_and_status():
    out = ext.run_browser_use("task pubblico", "public",
                              operator_ok=True)
    assert out["status"] == "blocked"
    assert "allowed_domains" in out["detail"]
    out = ext.run_browser_use("task", "public", operator_ok=True,
                              allowed_domains=("example.com",))
    assert out["status"] == "blocked"
    assert "llm_upstream" in out["detail"]
    with pytest.raises(ext.GuardError):
        ext.run_browser_use("task", "secret")
    out = ext.smoke_browser_use("https://example.com/", ())
    assert out["status"] == "blocked"  # no allowlist: not executed
    status = ext.status()
    browser = status["tools"]["browser-use-shadow"]
    assert browser["sandbox"]["state"] == "shadow"
    assert browser["sandbox"]["resident"] is False
    assert ext.main("browser-use-shadow",
                    ["run", "task", "--allow-domain",
                     "example.com"]) == 3
    assert ext.main("browser-use-shadow",
                    ["smoke", "https://example.com/"]) == 3
    plan = ext.plan("browser-use-shadow", "public")
    assert "Fase261" in plan["gate"]


# ------------------------------------------------------------- syncthing
def _capture_cmd(monkeypatch, stdout="CANARY-RAW-OUTPUT", rc=0):
    calls = []

    def fake_cmd(argv, timeout=15):
        calls.append(argv)
        return stdout, "", rc

    monkeypatch.setattr(android, "_cmd", fake_cmd)
    return calls


def test_syncthing_fallback_no_raw_output(monkeypatch):
    monkeypatch.delenv("SYNCTHING_API_KEY", raising=False)
    monkeypatch.setattr(android, "_syncthing_api_key", lambda: "")
    _capture_cmd(monkeypatch)
    status = android.sync_status()
    folders = android.sync_folders()
    for out in (status, folders):
        assert "raw" not in out and "folders_raw" not in out
        assert "CANARY-RAW-OUTPUT" not in json.dumps(out)
        assert out["fallback"] == "cli"
        assert out["rest"] == "skipped_no_api_key"
    assert folders["folders"] == []


def test_syncthing_rest_opener_no_proxy_no_redirect(monkeypatch):
    monkeypatch.setenv("SYNCTHING_API_KEY", "canary-key-value")
    seen = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, _n):
            return json.dumps(
                [{"id": "folder1", "path": "/home/operator/Private",
                  "devices": [{}, {}], "paused": False}]).encode()

    class FakeOpener:
        def open(self, req, timeout=None):
            seen["url"] = req.full_url
            seen["key_header"] = req.headers.get("X-api-key")
            return FakeResponse()

    def fake_build_opener(*handlers):
        seen["handlers"] = handlers
        return FakeOpener()

    monkeypatch.setattr(android.urllib.request, "build_opener",
                        fake_build_opener)
    out = android.sync_folders()
    assert seen["url"] == "http://127.0.0.1:8384/rest/config/folders"
    assert seen["key_header"] == "canary-key-value"
    proxies = [h for h in seen["handlers"]
               if isinstance(h, android.urllib.request.ProxyHandler)]
    assert proxies and proxies[0].proxies == {}
    assert any(isinstance(h, android._NoRedirect)
               for h in seen["handlers"])
    assert out["folders"] == [{"id": "folder1", "devices": 2,
                               "paused": False}]
    assert "/home/operator/Private" not in json.dumps(out)  # no paths
    assert "canary-key-value" not in json.dumps(out)
    # Fixed path allowlist: anything else never reaches the opener.
    seen.clear()
    assert android._syncthing_rest("/rest/system/config") is None
    assert android._syncthing_rest("http://evil.example/") is None
    assert seen == {}


def test_catalog_component_counts_unchanged():
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    components = json.loads(
        (ROOT / "config/component-state.json").read_text())
    assert len(catalog["entries"]) == 129
    assert len(components["components"]) == 110
    entry = next(e for e in catalog["entries"]
                 if e["id"] == "browser-use-shadow")
    assert entry["state"] == "shadow"
    assert entry["doc"] == "docs/261-browseruse-sandbox-syncthing.md"
    assert threading.active_count() >= 1  # fixture threads cleaned
