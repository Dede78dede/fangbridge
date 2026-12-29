"""Fase255 WebUI W2 manifest/arm inerte: test ermetici (porta effimera)."""
from __future__ import annotations

import hashlib
import http.client
import inspect
import json
import threading
from pathlib import Path

import pytest

from fangbridge.webui import manifest_arm, readonly

TOKEN = "test-token-w2-0123456789abcdef"
SECRET_FIXTURE = "FIXTURE-SECRET-NEVER-RENDER-67890"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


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
         "when": "memoria ricerca tool", "command": "scripts/tool",
         "internal_note": SECRET_FIXTURE,
         "cost": "local", "ram_mb": 10, "schema_tokens": 0,
         "tags": ["memoria"], "doc": "docs/x.md", "gate": ""}
        for i in range(6)]
    entries.append(
        {"id": "evil-excluded", "state": "excluded", "kind": "cli",
         "when": "memoria", "command": "scripts/tool",
         "internal_note": SECRET_FIXTURE, "cost": "local",
         "ram_mb": 10, "schema_tokens": 0, "tags": ["memoria"],
         "doc": "docs/y.md", "gate": ""})
    entries.append(
        {"id": "blocked-tool", "state": "blocked", "kind": "cli",
         "when": "memoria", "command": "scripts/tool",
         "internal_note": SECRET_FIXTURE, "cost": "local",
         "ram_mb": 10, "schema_tokens": 0, "tags": ["memoria"],
         "doc": "docs/y.md", "gate": ""})
    entries.append(
        {"id": "xss-tool", "state": "live", "kind": "cli",
         "when": "<script>alert(1)</script> memoria",
         "command": "scripts/tool", "internal_note": SECRET_FIXTURE,
         "cost": "local", "ram_mb": 10,
         "schema_tokens": 0, "tags": ["memoria"], "doc": "docs/z.md",
         "gate": ""})
    (root / "config/tool-catalog.json").write_text(
        json.dumps({"entries": entries}))
    (root / "config/component-state.json").write_text(json.dumps(
        {"components": [
            {"id": "webui", "state": "excluded", "detail": "legacy",
             "doc": "docs/COESIONE.md"},
            {"id": "webui-readonly", "state": "shadow", "detail": "W2",
             "doc": "docs/255.md"},
            {"id": "tool-0", "state": "live", "detail": "",
             "doc": "docs/x.md"}]}))
    clock = FakeClock()
    srv = readonly.make_server(
        port=0, root=root, token=TOKEN,
        ledger_path=tmp_path / "absent-ledger.sqlite3",
        executor_ledger_path=tmp_path / "absent-executor.sqlite3",
        clock=clock)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv, srv.server_address[1], clock, root
    srv.shutdown()
    srv.server_close()


def _req(port, method, path, headers=None, body=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    hdrs = dict(headers or {})
    if host is not None:
        hdrs["Host"] = host
    conn.request(method, path, body=body, headers=hdrs)
    resp = conn.getresponse()
    data = resp.read()
    out = (resp.status, dict(resp.getheaders()), data)
    conn.close()
    return out


def _auth():
    return {"Authorization": f"Bearer {TOKEN}"}


def _csrf(port):
    status, _, body = _req(port, "GET", "/api/csrf", _auth())
    assert status == 200
    return json.loads(body)["csrf_token"]


def _arm_headers(port, csrf, auth=None):
    return {**(auth if auth is not None else _auth()),
            "Origin": f"http://127.0.0.1:{port}",
            "Sec-Fetch-Site": "same-origin",
            "X-CSRF-Token": csrf,
            "Content-Type": "application/json"}


def _snapshot(root: Path):
    return {str(p.relative_to(root)): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def test_manifest_auth_deterministic_hash_counts_max3_no_command(server):
    _, port, _, _ = server
    assert _req(port, "GET", "/api/manifest")[0] == 401
    s1, h1, b1 = _req(port, "GET", "/api/manifest", _auth())
    s2, _, b2 = _req(port, "GET", "/api/manifest", _auth())
    assert s1 == s2 == 200 and b1 == b2  # deterministico byte a byte
    assert len(b1) <= 2048
    assert h1["Content-Type"].startswith("application/json")
    data = json.loads(b1)
    payload = {k: v for k, v in data.items() if k != "manifest_hash"}
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True)
    canon = (canon.replace("<", "\\u003c").replace(">", "\\u003e")
             .replace("&", "\\u0026"))
    assert data["manifest_hash"] == hashlib.sha256(
        canon.encode()).hexdigest()
    assert data["counts"]["catalog_total"] == 9
    assert data["counts"]["components_total"] == 3
    assert data["counts"]["catalog_by_state"]["excluded"] == 1
    assert data["legacy_webui"] == "excluded"
    assert data["arm"] == {"inert": True, "ttl_default_s": 60,
                           "ttl_max_s": 120, "enabled_actions": []}
    assert data["rules"]
    assert 1 <= len(data["cards"]) <= 3
    assert all("command" not in c for c in data["cards"])
    assert b'"command"' not in b1
    ids = [c["id"] for c in data["cards"]]
    assert "evil-excluded" not in ids and "blocked-tool" not in ids
    # query: max3, excluded/blocked mai, XSS mai markup grezzo
    status, _, body = _req(
        port, "GET", "/api/manifest?q=memoria", _auth())
    assert status == 200 and len(body) <= 2048
    assert len(json.loads(body)["cards"]) <= 3
    assert b"<script>" not in body
    assert SECRET_FIXTURE.encode() not in body
    assert TOKEN.encode() not in body


def test_manifest_size_cap_with_huge_catalog(tmp_path):
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    entries = [{"id": f"t-{i}-" + "x" * 200, "state": "live",
                "kind": "k" * 100, "when": "memoria " + "y" * 500,
                "command": SECRET_FIXTURE, "cost": "c" * 100,
                "ram_mb": 10, "tags": ["memoria"],
                "doc": "d" * 200, "gate": "g" * 200}
               for i in range(50)]
    (root / "config/tool-catalog.json").write_text(
        json.dumps({"entries": entries}))
    (root / "config/component-state.json").write_text(
        json.dumps({"components": []}))
    body = manifest_arm.build_manifest(root, "memoria")
    assert len(body) <= 2048
    assert SECRET_FIXTURE.encode() not in body
    assert body == manifest_arm.build_manifest(root, "memoria")


def test_manifest_no_atlas_subprocess_or_writes(server):
    _, port, _, root = server
    src = inspect.getsource(manifest_arm)
    imports = [ln for ln in src.splitlines()
               if ln.startswith(("import ", "from "))]
    assert not any("subprocess" in ln or "atlas" in ln.lower()
                   for ln in imports), imports
    assert "os.system" not in src and "Popen" not in src
    rsrc = inspect.getsource(readonly)
    assert "webui.server" not in rsrc and "from .server" not in rsrc
    assert "import server" not in rsrc
    before = _snapshot(root)
    csrf = _csrf(port)
    assert _req(port, "GET", "/api/manifest", _auth())[0] == 200
    assert _req(port, "POST", "/api/arm",
                _arm_headers(port, csrf), body=b"{}")[0] == 200
    assert _req(port, "POST", "/api/disarm",
                _arm_headers(port, csrf), body=b"{}")[0] == 200
    assert _snapshot(root) == before  # zero scritture


def test_arm_disarm_inert_rearm_409_health(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    status, _, body = _req(port, "POST", "/api/arm",
                           _arm_headers(port, csrf), body=b"{}")
    assert status == 200
    data = json.loads(body)
    assert data["armed"] is True and data["inert"] is True
    assert data["enabled_actions"] == [] and data["ttl_s"] == 60
    assert 0 < data["expires_in_s"] <= 60
    assert "andrea_ok" not in data and "broker" not in body.decode()
    health = json.loads(_req(port, "GET", "/api/health", _auth())[2])
    assert health["armed"] is True and health["enabled_actions"] == []
    assert health["mode"] == "w2-manifest-arm-inert"
    # re-arm mentre armato: 409, stato invariato
    status, _, body = _req(port, "POST", "/api/arm",
                           _arm_headers(port, csrf),
                           body=b'{"ttl_s": 10}')
    assert status == 409 and json.loads(body)["armed"] is True
    status, _, body = _req(port, "POST", "/api/disarm",
                           _arm_headers(port, csrf), body=b"{}")
    assert status == 200 and json.loads(body)["armed"] is False
    # disarm idempotente
    assert _req(port, "POST", "/api/disarm",
                _arm_headers(port, csrf), body=b"{}")[0] == 200
    health = json.loads(_req(port, "GET", "/api/health", _auth())[2])
    assert health["armed"] is False and health["disarmed"] is True


def test_arm_cookie_browser_flow(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    headers = _arm_headers(port, csrf,
                           auth={"Cookie": f"fang_webui={TOKEN}"})
    assert _req(port, "POST", "/api/arm", headers, body=b"{}")[0] == 200
    assert _req(port, "POST", "/api/disarm", headers,
                body=b"{}")[0] == 200
    # cockpit: csrf synchronizer incorporato, bearer mai renderizzato
    status, _, body = _req(port, "GET", "/", _auth())
    assert status == 200 and csrf.encode() in body
    assert TOKEN.encode() not in body
    assert b"enabled_actions" in body


def test_arm_auth_csrf_origin_secfetch_denied(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    good = _arm_headers(port, csrf)
    cases = [
        ({k: v for k, v in good.items() if k != "Authorization"}, 401),
        ({**good, "Authorization": "Bearer wrong-token-0123456789"}, 401),
        ({**good, "Authorization": "Bearer wrong-token-0123456789",
          "Cookie": f"fang_webui={TOKEN}"}, 401),
        ({k: v for k, v in good.items() if k != "X-CSRF-Token"}, 403),
        ({**good, "X-CSRF-Token": "wrong-csrf"}, 403),
        ({k: v for k, v in good.items() if k != "Origin"}, 403),
    ]
    for headers, expected in cases[:6]:
        status = _req(port, "POST", "/api/arm", headers, body=b"{}")[0]
        assert status == expected, (headers, status)
    health = json.loads(_req(port, "GET", "/api/health", _auth())[2])
    assert health["armed"] is False


def test_arm_origin_secfetch_denied(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    good = _arm_headers(port, csrf)
    cases = [
        ({**good, "Origin": f"http://127.0.0.1:{port}/"}, 403),
        ({**good, "Origin": "http://127.0.0.1:9"}, 403),
        ({**good, "Origin": "null"}, 403),
        ({k: v for k, v in good.items() if k != "Sec-Fetch-Site"}, 403),
        ({**good, "Sec-Fetch-Site": "cross-site"}, 403),
        ({**good, "Sec-Fetch-Site": "same-site"}, 403),
    ]
    for headers, expected in cases:
        status = _req(port, "POST", "/api/arm", headers, body=b"{}")[0]
        assert status == expected, (headers, status)
    health = json.loads(_req(port, "GET", "/api/health", _auth())[2])
    assert health["armed"] is False


def test_arm_host_rebinding_denied(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    status = _req(port, "POST", "/api/arm", _arm_headers(port, csrf),
                  body=b"{}", host="evil.example.com")[0]
    assert status == 403


def test_arm_ttl_bounds_and_body_validation(server):
    _, port, clock, _ = server
    csrf = _csrf(port)
    headers = _arm_headers(port, csrf)
    for body in (b'{"ttl_s": 121}', b'{"ttl_s": 0}', b'{"ttl_s": -1}',
                 b'{"ttl_s": "60"}', b'{"ttl_s": true}',
                 b'{"ttl_s": 60, "extra": 1}', b'not-json',
                 b'[1,2]'):
        assert _req(port, "POST", "/api/arm", headers,
                    body=body)[0] == 400, body
    bad_ctype = {**headers, "Content-Type": "text/plain"}
    assert _req(port, "POST", "/api/arm", bad_ctype,
                body=b'{"ttl_s": 60}')[0] == 400
    assert _req(port, "POST", "/api/disarm", headers,
                body=b'{"ttl_s": 60}')[0] == 400
    # ttl max ammesso (finestra rate-limit scaduta via fake clock)
    clock.now += 61
    status, _, body = _req(port, "POST", "/api/arm", headers,
                           body=b'{"ttl_s": 120}')
    assert status == 200 and json.loads(body)["ttl_s"] == 120
    assert manifest_arm.validate_ttl(None) == 60
    with pytest.raises(ValueError):
        manifest_arm.validate_ttl(121)


def test_arm_ttl_expiry_fake_clock(server):
    _, port, clock, _ = server
    csrf = _csrf(port)
    headers = _arm_headers(port, csrf)
    assert _req(port, "POST", "/api/arm", headers,
                body=b'{"ttl_s": 10}')[0] == 200
    clock.now += 11
    health = json.loads(_req(port, "GET", "/api/health", _auth())[2])
    assert health["armed"] is False  # scaduto da solo, in memoria
    assert _req(port, "POST", "/api/arm", headers,
                body=b'{"ttl_s": 10}')[0] == 200


def test_arm_rate_limit_429(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    headers = _arm_headers(port, csrf)
    statuses = [_req(port, "POST", "/api/disarm", headers,
                     body=b"{}")[0]
                for _ in range(manifest_arm.ARM_RATE_LIMIT)]
    assert statuses == [200] * manifest_arm.ARM_RATE_LIMIT
    status, hdrs, _ = _req(port, "POST", "/api/disarm", headers,
                           body=b"{}")
    assert status == 429 and int(hdrs["Retry-After"]) >= 1


def test_methods_405(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    for method, path, allow in (
            ("POST", "/api/manifest", "GET, HEAD"),
            ("POST", "/api/health", "GET, HEAD"),
            ("POST", "/api/capabilities", "GET, HEAD"),
            ("GET", "/api/arm", "POST"),
            ("GET", "/api/disarm", "POST"),
            ("PUT", "/api/arm", "POST"),
            ("DELETE", "/api/disarm", "POST"),
            ("PATCH", "/api/manifest", "GET, HEAD")):
        status, hdrs, _ = _req(port, method, path,
                               _arm_headers(port, csrf), body=b"{}")
        assert status == 405 and hdrs["Allow"] == allow, (method, path)


def test_no_secrets_in_w2_outputs(server):
    _, port, _, _ = server
    csrf = _csrf(port)
    _req(port, "POST", "/api/arm", _arm_headers(port, csrf), body=b"{}")
    for path in ("/", "/api/manifest", "/api/health", "/api/audit",
                 "/api/capabilities?q=memoria", "/events?once=1"):
        status, _, body = _req(port, "GET", path, _auth())
        assert status == 200, path
        assert SECRET_FIXTURE.encode() not in body, path
        assert TOKEN.encode() not in body, path
    # csrf solo dove serve: mai in manifest/health
    for path in ("/api/manifest", "/api/health"):
        assert csrf.encode() not in _req(
            port, "GET", path, _auth())[2], path
    assert _req(port, "GET", "/api/csrf")[0] == 401
