"""Fase 39: Lean LSP MCP minimo, profilo matematica opt-in.

Toolchain Lean assente su local-host (blocco con evidenza in docs/59 e
REGISTRO-SCARTI): i test non richiedono Lean. Il protocollo LSP e'
verificato contro un mock stdlib che parla framing Content-Length e
risponde a initialize/publishDiagnostics/plainGoal/hover; il resto
protegge gate chiusi, path traversal, trigger potential e coerenza
profilo/catalogo/gate L1/documenti.
"""
import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MOCK_LEAN = r'''
import json, sys
def read_msg():
    length = None
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1])
    return json.loads(sys.stdin.buffer.read(length))
def send(obj):
    body = json.dumps(obj).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    sys.stdout.buffer.flush()
while True:
    msg = read_msg()
    if msg is None or msg.get("method") == "exit":
        break
    method, rid = msg.get("method"), msg.get("id")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": rid, "result": {"capabilities": {}}})
    elif method == "textDocument/didOpen":
        uri = msg["params"]["textDocument"]["uri"]
        text = msg["params"]["textDocument"]["text"]
        diags = []
        if "sorry" in text:
            diags = [{"severity": 2, "message": "declaration uses 'sorry'",
                      "range": {"start": {"line": 0, "character": 0},
                                "end": {"line": 0, "character": 5}}}]
        send({"jsonrpc": "2.0",
              "method": "textDocument/publishDiagnostics",
              "params": {"uri": uri, "diagnostics": diags}})
    elif method == "$/lean/plainGoal":
        send({"jsonrpc": "2.0", "id": rid,
              "result": {"goals": ["n : Nat\n⊢ n + 0 = n"]}})
    elif method == "textDocument/hover":
        send({"jsonrpc": "2.0", "id": rid,
              "result": {"contents": {"kind": "markdown",
                                      "value": "Nat.add_zero"}}})
'''


def _load_lean(monkeypatch, tmp_path, with_mock=True):
    project = tmp_path / "lean-minimal"
    (project / "LeanMinimal").mkdir(parents=True)
    (project / "lean-toolchain").write_text("leanprover/lean4:v4.30.0\n")
    (project / "LeanMinimal" / "Basic.lean").write_text(
        "theorem t (n : Nat) : n + 0 = n := Nat.add_zero n\n")
    monkeypatch.setenv("FANG_LEAN_PROJECT", str(project))
    for gate in ("FANG_LEAN_ALLOW_BUILD", "FANG_LEAN_ALLOW_RUN",
                 "FANG_LEAN_ALLOW_SEARCH"):
        monkeypatch.delenv(gate, raising=False)
    if with_mock:
        mock = tmp_path / "lean"
        mock.write_text("#!/usr/bin/env python3\n" + MOCK_LEAN)
        mock.chmod(mock.stat().st_mode | stat.S_IEXEC)
        monkeypatch.setenv("FANG_LEAN_BIN", str(mock))
    else:
        monkeypatch.setenv("FANG_LEAN_BIN", str(tmp_path / "assente"))
    spec = importlib.util.spec_from_file_location(
        "fangbridge_lean", ROOT / "mcp-servers" / "fangbridge_lean.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_status_backend_absent_is_honest(monkeypatch, tmp_path):
    lean = _load_lean(monkeypatch, tmp_path, with_mock=False)
    status = lean.handler("lean_status", {})
    assert status["backend_available"] is False
    assert status["pinned_toolchain"] == "leanprover/lean4:v4.30.0"
    assert status["mathlib"] is False
    assert not any(status["gates"].values())
    for tool, args in (
            ("lean_diagnostics", {"file": "LeanMinimal/Basic.lean"}),
            ("lean_goals", {"file": "LeanMinimal/Basic.lean",
                            "line": 0, "character": 0}),
            ("lean_hover", {"file": "LeanMinimal/Basic.lean",
                            "line": 0, "character": 0})):
        result = lean.handler(tool, args)
        assert result["error"] == "backend_unavailable", tool
        assert result["epistemic_status"] == "unverified_backend_absent"


def test_lsp_diagnostics_goals_hover_via_mock(monkeypatch, tmp_path):
    lean = _load_lean(monkeypatch, tmp_path)
    clean = lean.handler("lean_diagnostics",
                         {"file": "LeanMinimal/Basic.lean"})
    assert clean["error_count"] == 0 and clean["sorry_warnings"] == 0
    assert clean["epistemic_status"] == "kernel_checked_no_errors_no_sorry"
    dirty = lean.handler("lean_diagnostics", {
        "file": "LeanMinimal/Basic.lean",
        "content": "theorem t : True := by sorry\n"})
    assert dirty["sorry_warnings"] == 1
    assert dirty["epistemic_status"] == "diagnostics_present_not_verified"
    goals = lean.handler("lean_goals", {
        "file": "LeanMinimal/Basic.lean", "line": 0, "character": 10})
    assert "n + 0 = n" in goals["goals"]["goals"][0]
    hover = lean.handler("lean_hover", {
        "file": "LeanMinimal/Basic.lean", "line": 0, "character": 10})
    assert "Nat.add_zero" in hover["hover"]["contents"]["value"]


def test_gates_closed_by_default_and_search_local(monkeypatch, tmp_path):
    lean = _load_lean(monkeypatch, tmp_path)
    for tool, args in (("lean_build", {}),
                       ("lean_run", {"file": "LeanMinimal/Basic.lean"}),
                       ("lean_search", {"query": "add_zero"})):
        result = lean.handler(tool, args)
        assert result["error"] == "gate_closed", tool
    monkeypatch.setenv("FANG_LEAN_ALLOW_SEARCH", "1")
    found = lean.handler("lean_search", {"query": "add_zero"})
    assert found["remote"] is False and len(found["hits"]) == 1
    assert found["hits"][0]["file"].endswith("Basic.lean")


def test_path_traversal_and_limits(monkeypatch, tmp_path):
    lean = _load_lean(monkeypatch, tmp_path)
    for bad in ("../fuori.lean", "/etc/passwd.lean", "Basic.txt"):
        result = lean.handler("lean_diagnostics", {"file": bad})
        assert result["error"] in ("path_outside_project", "invalid_file")
    big = lean.handler("lean_diagnostics", {
        "file": "LeanMinimal/Basic.lean", "content": "x" * 70000})
    assert big["error"] == "content_too_large"
    pos = lean.handler("lean_goals", {
        "file": "LeanMinimal/Basic.lean", "line": -1, "character": 0})
    assert pos["error"] == "invalid_position"


def test_profile_catalog_trigger_gate_coherence():
    # Profilo/catalogo sono config runtime gitignored: su local-host devono
    # esistere e coerere; in CI pulita il controllo si salta (Fase32).
    profile_path = ROOT / "mcp-profiles" / "matematica.json"
    catalog_path = ROOT / "mcp-catalog.json"
    if profile_path.exists() and catalog_path.exists():
        profile = json.loads(profile_path.read_text())
        entry = profile["servers"]["fangbridge-lean"]
        assert entry["_profile"] == "matematica"
        assert entry["_status"] == "experimental"
        assert entry["env"] == {}
        catalog = json.loads(catalog_path.read_text())
        cat = catalog["servers"]["fangbridge-lean"]
        assert cat["disabled"] is True and cat["_profile"] == "matematica"
    router = (ROOT / "mcp-servers" / "fangbridge_meta_router.py").read_text()
    lean_at = router.index("prova formale")
    sympy_at = router.index("simbolico|simbolica")
    assert lean_at < sympy_at  # trigger Lean prima di teorema/dimostra
    assert '"potential"' in router[lean_at:lean_at + 600]
    gate = (ROOT / "hooks" / "tool_call_before_gate.py").read_text()
    assert r"lean_(build|run|search)" in gate
    assert r"lean_(status|diagnostics|goals|hover)" in gate


def test_project_pinned_no_mathlib_and_docs_record_block():
    toolchain = (ROOT / "lean-minimal" / "lean-toolchain").read_text()
    assert toolchain.strip() == "leanprover/lean4:v4.30.0"
    lakefile = (ROOT / "lean-minimal" / "lakefile.toml").read_text()
    assert "require" not in lakefile  # nessuna dipendenza, niente Mathlib
    assert "[[require]]" not in lakefile
    basic = (ROOT / "lean-minimal" / "LeanMinimal" / "Basic.lean").read_text()
    assert "by sorry" not in basic and "\n  sorry" not in basic
    report = (ROOT / "docs" / "59-fase39-lean-lsp.md").read_text()
    for needle in ("backend_unavailable", "Mathlib", "gate",
                   "Nessun push", "sorryAx"):
        assert needle in report, needle
    registro = (ROOT / "docs" / "REGISTRO-SCARTI.md").read_text()
    assert "Fase 39" in registro and "Lean" in registro
    scheda = (ROOT / "docs" / "esperimenti" / "README.md").read_text()
    assert "lean-lsp" in scheda and "Fase 39" in scheda


def test_mcp_contract_stdio():
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "lean_status", "arguments": {}}},
    ]
    env = {k: v for k, v in os.environ.items()
           if not any(s in k for s in ("KEY", "TOKEN", "SECRET"))}
    env.pop("FANG_LEAN_BIN", None)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "mcp-servers" / "fangbridge_lean.py")],
        input="\n".join(json.dumps(m) for m in msgs) + "\n",
        capture_output=True, text=True, timeout=30, env=env, cwd=ROOT)
    objs = {json.loads(line)["id"]: json.loads(line)
            for line in proc.stdout.splitlines() if line.strip()}
    tools = [t["name"] for t in objs[2]["result"]["tools"]]
    assert tools == ["lean_status", "lean_diagnostics", "lean_goals",
                     "lean_hover", "lean_build", "lean_run", "lean_search"]
    status = json.loads(objs[3]["result"]["content"][0]["text"])
    assert status["pinned_toolchain"] == "leanprover/lean4:v4.30.0"
