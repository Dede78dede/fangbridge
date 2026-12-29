"""Fase242 WebUI W1 read-only: test ermetici (porta effimera, tmp)."""
from __future__ import annotations

import http.client
import inspect
import json
import sqlite3
import stat
import threading
from pathlib import Path

import pytest

from fangbridge.webui import readonly

TOKEN = "test-token-0123456789abcdef"
SECRET_FIXTURE = "FIXTURE-SECRET-NEVER-RENDER-12345"


@pytest.fixture()
def server(tmp_path):
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    (root / "src/fangbridge/webui/static").mkdir(parents=True)
    (root / "src/fangbridge/__init__.py").write_text(
        '__version__ = "8.0.0"\n')
    (root / "src/fangbridge/webui/static/htmx.min.js").write_text(
        "/* htmx fixture */")
    entries = [
        {"id": f"tool-{i}", "state": "live", "kind": "cli",
         "when": "memoria ricerca tool", "command": "scripts/x",
         "cost": "local", "ram_mb": 10, "schema_tokens": 0,
         "tags": ["memoria"], "doc": "docs/x.md", "gate": ""}
        for i in range(6)]
    entries.append(
        {"id": "evil-excluded", "state": "excluded", "kind": "cli",
         "when": "memoria", "command": "scripts/y", "cost": "local",
         "ram_mb": 10, "schema_tokens": 0, "tags": ["memoria"],
         "doc": "docs/y.md", "gate": ""})
    entries.append(
        {"id": "xss-tool", "state": "live", "kind": "cli",
         "when": "<script>alert(1)</script> memoria",
         "command": "scripts/z", "cost": "local", "ram_mb": 10,
         "schema_tokens": 0, "tags": ["memoria"], "doc": "docs/z.md",
         "gate": ""})
    (root / "config/tool-catalog.json").write_text(
        json.dumps({"entries": entries}))
    (root / "config/component-state.json").write_text(json.dumps(
        {"components": [{"id": "webui", "state": "shadow",
                         "detail": "W1", "doc": "docs/242.md"}]}))
    ledger = tmp_path / "unified-ledger.sqlite3"
    db = sqlite3.connect(ledger)
    db.execute(
        "CREATE TABLE events(id INTEGER PRIMARY KEY, ts REAL, kind TEXT,"
        " source TEXT, experiment TEXT, variant TEXT, data_class TEXT,"
        " cache_miss INTEGER, output_tokens INTEGER, total_tokens INTEGER,"
        " quality REAL, critical INTEGER, task_hash TEXT, meta_json TEXT)")
    db.execute(
        "INSERT INTO events VALUES(1,1,'outcome','s','exp','control',"
        "'internal',10,5,15,1.0,0,?,?)",
        (SECRET_FIXTURE, json.dumps({"prompt": SECRET_FIXTURE})))
    db.execute(
        "INSERT INTO events VALUES(2,2,'budget','s','','','internal',"
        "100,20,120,NULL,0,'','{}')")
    db.commit()
    db.close()
    executor = tmp_path / "lazy-executor.sqlite3"
    db = sqlite3.connect(executor)
    db.execute("CREATE TABLE outcomes(decision TEXT, outcome TEXT)")
    db.execute("CREATE TABLE reservations(component TEXT, ram_mb INT,"
               " state TEXT, ts REAL)")
    db.execute("INSERT INTO outcomes VALUES('admit','ok')")
    db.commit()
    db.close()
    srv = readonly.make_server(port=0, root=root, token=TOKEN,
                               ledger_path=ledger,
                               executor_ledger_path=executor)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv, srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def _req(port, method, path, headers=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    hdrs = dict(headers or {})
    if host is not None:
        hdrs["Host"] = host
    conn.request(method, path, headers=hdrs)
    resp = conn.getresponse()
    body = resp.read()
    out = (resp.status, dict(resp.getheaders()), body)
    conn.close()
    return out


def _auth():
    return {"Authorization": f"Bearer {TOKEN}"}


def test_auth_denied_without_token(server):
    _, port = server
    assert _req(port, "GET", "/api/health")[0] == 401
    assert _req(port, "GET", "/")[0] == 401
    bad = {"Authorization": "Bearer wrong-token-0000000000"}
    assert _req(port, "GET", "/api/health", bad)[0] == 401


def test_health_shape_and_headers(server):
    _, port = server
    status, headers, body = _req(port, "GET", "/api/health", _auth())
    assert status == 200
    data = json.loads(body)
    assert data["mode"] == "w2-manifest-arm-inert"
    assert data["armed"] is False and data["enabled_actions"] == []
    assert data["bind"] == "127.0.0.1" and data["version"] == "8.0.0"
    assert "uptime_s" in data and "pss_mb" in data
    assert headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store"


def test_bootstrap_cookie_redirect(server):
    _, port = server
    status, headers, _ = _req(port, "GET", f"/?token={TOKEN}")
    assert status == 302 and headers["Location"] == "/"
    cookie = headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    status, _, body = _req(
        port, "GET", "/", {"Cookie": f"fang_webui={TOKEN}"})
    assert status == 200 and b"manifest/arm inerte" in body
    # token in query NON vale per /api/*
    assert _req(port, "GET", f"/api/health?token={TOKEN}")[0] == 401


def test_post_put_delete_405(server):
    _, port = server
    for method in ("POST", "PUT", "DELETE", "PATCH"):
        status, headers, _ = _req(port, method, "/api/health", _auth())
        assert status == 405 and headers["Allow"] == "GET, HEAD"


def test_host_rebinding_and_origin_rejected(server):
    _, port = server
    status, _, _ = _req(port, "GET", "/api/health", _auth(),
                        host="evil.example.com")
    assert status == 403
    headers = {**_auth(), "Origin": "http://evil.example.com"}
    assert _req(port, "GET", "/api/health", headers)[0] == 403
    headers = {**_auth(), "Origin": f"http://127.0.0.1:{port}"}
    assert _req(port, "GET", "/api/health", headers)[0] == 200


def test_bind_loopback_hardcoded(server):
    srv, _ = server
    assert srv.server_address[0] == "127.0.0.1"
    assert readonly.HOST == "127.0.0.1"
    src = inspect.getsource(readonly)
    assert '"--host"' not in src and "'--host'" not in src
    assert "0.0.0.0" not in src


def test_capabilities_max3_and_excluded_never(server):
    _, port = server
    status, _, body = _req(port, "GET", "/api/capabilities?q=memoria",
                           _auth())
    assert status == 200
    cards = json.loads(body)["cards"]
    assert 1 <= len(cards) <= 3
    assert all(c["id"] != "evil-excluded" for c in cards)


def test_xss_escaped_in_fragment(server):
    _, port = server
    q = "%3Cscript%3Ealert(1)%3C/script%3E"
    status, _, body = _req(
        port, "GET", f"/fragment/capabilities?q={q}", _auth())
    assert status == 200
    assert b"<script>alert(1)</script>" not in body
    assert b"&lt;script&gt;" in body


def test_no_secret_or_prompt_in_outputs(server):
    _, port = server
    for path in ("/", "/api/budget", "/api/outcomes",
                 "/api/executor/admissions", "/api/audit",
                 "/events?once=1"):
        status, _, body = _req(port, "GET", path, _auth())
        assert status == 200, path
        assert SECRET_FIXTURE.encode() not in body, path
        assert TOKEN.encode() not in body, path


def test_budget_outcomes_executor_aggregates(server):
    _, port = server
    budget = json.loads(_req(port, "GET", "/api/budget", _auth())[2])
    assert budget["available"] is True
    assert budget["events_by_kind"]["budget"] == 1
    outcomes = json.loads(_req(port, "GET", "/api/outcomes", _auth())[2])
    assert outcomes["total_outcomes"] == 1
    assert outcomes["experiments"][0]["experiment"] == "exp"
    adm = json.loads(
        _req(port, "GET", "/api/executor/admissions", _auth())[2])
    assert adm["available"] is True and adm["decisions"] == {"admit": 1}


def test_sse_heartbeat_once_and_head(server):
    _, port = server
    status, headers, body = _req(port, "GET", "/events?once=1", _auth())
    assert status == 200
    assert headers["Content-Type"] == "text/event-stream"
    assert b"event: heartbeat" in body
    status, _, body = _req(port, "HEAD", "/api/health", _auth())
    assert status == 200 and body == b""


def test_token_file_permissions(tmp_path):
    path = tmp_path / "state/webui-readonly/token"
    token = readonly.ensure_token(path)
    assert len(token) >= 16
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert readonly.ensure_token(path) == token  # stabile, nessuna riscrittura
