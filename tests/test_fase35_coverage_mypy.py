"""Fase 35 — copertura in-process hook lotto1 strict + config gate.

Gli hook girano normalmente come subprocess (non tracciati da coverage):
qui sono importati e chiamati direttamente, con log/DB su tmp, cosi' la
branch coverage src+hooks misura anche gate/audit/health/turn_end.
Nessuna rete, nessun file reale toccato.
"""
import importlib.machinery
import importlib.util
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "hooks"
sys.path.insert(0, str(HOOKS))


def _load(name: str, filename: str):
    loader = importlib.machinery.SourceFileLoader(name, str(HOOKS / filename))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


audit_log = _load("audit_log", "audit_log.py")
gate = _load("fase35_gate", "tool_call_before_gate.py")
health = _load("fase35_health", "health_refresh_hook.py")
turn_end = _load("fase35_turn_end", "turn_end_hook.py")
on_error = _load("fase35_on_error", "on_error_hook.py")
subagent = _load("fase35_subagent", "subagent_tracker_hook.py")


# --- gate L1 -------------------------------------------------------------
@pytest.mark.parametrize("cmd,expected", [
    ("rm -rf /", "deny"), ("rm -fr ~", "deny"), ("sudo rm -r -f /home/x", "deny"),
    ("rm --recursive --force $HOME", "deny"), ("rm -rf /tmp/build", "ask"),
    ("rm file.txt", None), ("ls -la", None), ("rm -r /tmp/x", None),
])
def test_rm_decision(cmd, expected):
    assert gate._rm_decision(cmd) == expected


def test_parse_rm_args_and_deny_reason():
    assert gate._parse_rm_args(["-rf", "--", "/tmp/x"]) == (True, True, ["/tmp/x"])
    assert gate._parse_rm_args(["--recursive", "a", "b"]) == (True, False, ["a", "b"])
    assert gate._deny_reason("mkfs.ext4 /dev/sda", gate.DENY_PATTERNS)
    assert gate._deny_reason("echo ok", gate.DENY_PATTERNS) is None


def _run_gate(monkeypatch, capsys, payload):
    calls = []
    monkeypatch.setattr(gate, "audit", lambda *a: calls.append(a))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    with pytest.raises(SystemExit) as exc:
        gate.main()
    assert exc.value.code == 0
    return capsys.readouterr().out.strip(), calls


def test_gate_main_deny_ask_allow_mcp(monkeypatch, capsys):
    out, calls = _run_gate(monkeypatch, capsys, {
        "tool_name": "exec_shell", "tool_input": {"command": "rm -rf /"}})
    assert json.loads(out)["decision"] == "deny" and calls[0][3] == "deny"

    out, _ = _run_gate(monkeypatch, capsys, {
        "tool_name": "bash", "tool_input": {"command": "git push --force origin main"}})
    assert json.loads(out)["decision"] == "ask"

    out, _ = _run_gate(monkeypatch, capsys, {
        "tool_name": "exec_shell", "tool_input": {"command": "ls -la"}})
    assert out == ""

    out, _ = _run_gate(monkeypatch, capsys, {"tool_name": "mcp_x_wipe_all", "tool_input": {}})
    assert json.loads(out)["decision"] == "deny"

    out, _ = _run_gate(monkeypatch, capsys, {"tool_name": "mcp_x_delete_item", "tool_input": {}})
    assert json.loads(out)["decision"] == "ask"

    out, _ = _run_gate(monkeypatch, capsys, {"tool_name": "mcp_x_search", "tool_input": {}})
    assert out == ""

    out, _ = _run_gate(monkeypatch, capsys, {"tool_name": "read_file", "tool_input": {}})
    assert out == ""


def test_gate_main_invalid_payload_fail_open(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    with pytest.raises(SystemExit) as exc:
        gate.main()
    assert exc.value.code == 0
    assert capsys.readouterr().out == ""


# --- audit ---------------------------------------------------------------
def test_audit_writes_jsonl_and_rotates(tmp_path, monkeypatch):
    log = tmp_path / "negation-audit.jsonl"
    monkeypatch.setattr(audit_log, "LOG", log)
    audit_log.audit("L1", "locale", "exec_shell", "deny", "rm", "s1")
    rec = json.loads(log.read_text().strip())
    assert rec["decisione"] == "deny" and rec["regola"] == "rm"
    monkeypatch.setattr(audit_log, "MAX_BYTES", 1)
    audit_log.audit("L1", "locale", "exec_shell", "ask", "git", "s1")
    assert log.with_suffix(".jsonl.1").exists()
    assert json.loads(log.read_text().strip())["decisione"] == "ask"


# --- health --------------------------------------------------------------
def test_config_is_enabled():
    assert health.config_is_enabled({}) is True
    assert health.config_is_enabled({"enabled": False}) is False
    assert health.config_is_enabled({"disabled": True, "enabled": True}) is False
    assert health.config_is_enabled("nope") is False


def test_probe_spawn_error_and_protocol_ok():
    ok, _lat, cls = health.probe("/nonexistent/fase35-bin", [])
    assert ok is False and cls.startswith("spawn_error")
    code = (
        "import json,sys; sys.stdin.read();"
        "print(json.dumps({'jsonrpc':'2.0','id':1,'result':"
        "{'serverInfo':{},'protocolVersion':'2024-11-05'}}));"
        "print(json.dumps({'jsonrpc':'2.0','id':2,'result':{'tools':[]}}))"
    )
    ok, _lat, cls = health.probe(sys.executable, ["-c", code], timeout=10.0)
    assert (ok, cls) == (True, "ok")


# --- turn_end ------------------------------------------------------------
def test_turn_end_classify_telemetry_consolidate(tmp_path, monkeypatch):
    assert turn_end._classify("token di sicurezza") == "security"
    assert turn_end._classify("qualcosa") == "other"
    log = tmp_path / "turn_usage.jsonl"
    monkeypatch.setattr(turn_end, "LOG", str(log))
    turn_end._telemetry({"model": "m", "usage": {"input_tokens": 5}})
    assert json.loads(log.read_text().strip())["input_tokens"] == 5

    db = tmp_path / "tiered.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE l0_raw (id INTEGER PRIMARY KEY, content TEXT)")
    conn.execute("CREATE TABLE l1_atomic (id INTEGER PRIMARY KEY, l0_ref INTEGER,"
                 " fact TEXT, category TEXT, confidence REAL, ts TEXT)")
    conn.execute("INSERT INTO l0_raw VALUES (1, 'ricorda la memoria del progetto')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(turn_end, "TIERED", str(db))
    assert turn_end._consolidate() == 1
    assert turn_end._consolidate() == 0

    monkeypatch.setattr(turn_end, "PRECOMPUTED", str(tmp_path / "absent.json"))
    turn_end._rag_preload()  # fail-open, nessuna eccezione


def test_turn_end_main_invalid(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    # payload valido ma senza dati: telemetry su LOG reale evitato da tmp sotto
    monkeypatch.setattr(turn_end, "LOG", "/nonexistent-dir-fase35/x.jsonl")
    monkeypatch.setattr(turn_end, "TIERED", "/nonexistent-dir-fase35/x.db")
    monkeypatch.setattr(turn_end, "PRECOMPUTED", "/nonexistent-dir-fase35/x.json")
    with pytest.raises(SystemExit) as exc:
        turn_end.main()
    assert exc.value.code == 0


# --- on_error / subagent -------------------------------------------------
def test_on_error_fail_open(tmp_path, monkeypatch):
    monkeypatch.setattr(on_error, "MCP_SERVERS", str(tmp_path))
    for payload in ("not json", "{}", json.dumps({"message": "boom"})):
        monkeypatch.setattr(sys, "stdin", io.StringIO(payload))
        with pytest.raises(SystemExit) as exc:
            on_error.main()
        assert exc.value.code == 0


def test_subagent_tracker_writes(tmp_path, monkeypatch):
    log = tmp_path / "turn_usage.jsonl"
    monkeypatch.setattr(subagent, "LOG", str(log))
    for event, kind in [("subagent_spawn", "subagent_spawn"),
                        ("subagent_complete", "subagent_complete"),
                        ("altro", "altro")]:
        monkeypatch.setattr(sys, "stdin", io.StringIO(
            json.dumps({"event": event, "agent_name": "a", "model": "m"})))
        with pytest.raises(SystemExit):
            subagent.main()
        last = json.loads(log.read_text().strip().splitlines()[-1])
        assert last["event"] == kind


# --- config gate Fase 35 -------------------------------------------------
def test_coverage_and_mypy_config():
    import tomllib  # stdlib >=3.11; CI 3.13, local-host 3.14

    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    run = cfg["tool"]["coverage"]["run"]
    assert run["branch"] is True
    assert set(run["source"]) == {"src/fangbridge", "hooks"}
    assert cfg["tool"]["coverage"]["report"]["fail_under"] > 0
    overrides = cfg["tool"]["mypy"]["overrides"]
    modules = {m for o in overrides for m in o["module"]}
    for expected in ("audit_log", "tool_call_before_gate", "health_refresh_hook",
                     "turn_end_hook", "on_error_hook", "subagent_tracker_hook",
                     "fangbridge.core.db", "fangbridge.core.memory",
                     "fangbridge.core.memory_tiers", "fangbridge.resilience.defense"):
        assert expected in modules
    # Fase148: warn_return_any pieno solo override strict lotto 1;
    # override ratchet legacy (kaprekar_rag ecc.) e' separato e nominato.
    strict = [o for o in overrides if "audit_log" in o["module"]]
    assert len(strict) == 1
    assert strict[0].get("warn_return_any") is True
    assert strict[0].get("warn_unused_ignores") is True
    ratchet = [o for o in overrides if o is not strict[0]]
    assert ratchet and all(
        set(o["module"]) <= {"fangbridge.utils.kaprekar_rag",
                             "fangbridge.utils.discrete_opt",
                             "fangbridge.public_research"}
        for o in ratchet)
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "coverage run" in ci and "coverage report" in ci
    assert "tool_call_before_gate" in ci
    req = (ROOT / "requirements-dev.txt").read_text()
    assert "coverage==" in req
