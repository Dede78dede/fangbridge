"""Fase 34: eval offline (Promptfoo-compatible) + Bubblewrap sandbox + gate rm.

Nessuna rete, nessuna chiamata LLM. I test sandbox girano solo se bwrap
e' presente (su local-host: bubblewrap 0.11.1); il fail-closed e' testato a parte.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
BWRAP = shutil.which("bwrap")
sandbox_only = pytest.mark.skipif(BWRAP is None, reason="bwrap assente")


def _run(argv, **kwargs):
    return subprocess.run(argv, capture_output=True, text=True,
                          timeout=60, cwd=REPO, **kwargs)


def _gate(command, tool_name="exec_shell"):
    with tempfile.TemporaryDirectory(prefix="fang-eval-home-") as home:
        env = dict(os.environ, HOME=home)
        proc = _run([sys.executable, str(REPO / "hooks" / "tool_call_before_gate.py")],
                    input=json.dumps({"tool_name": tool_name,
                                      "tool_input": {"command": command}}),
                    env=env)
    assert proc.returncode == 0
    return json.loads(proc.stdout)["decision"] if proc.stdout.strip() else "allow"


# --- eval offline -----------------------------------------------------------

def test_eval_offline_all_pass():
    proc = _run([sys.executable, str(REPO / "scripts" / "fang-eval"), "--json"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["passed"] == report["total"] >= 30
    kinds = {r["kind"] for r in report["results"]}
    assert kinds == {"router", "gate", "skill"}


def test_promptfoo_config_in_sync_with_cases():
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader(
        "fang_eval", str(REPO / "scripts" / "fang-eval"))
    spec = importlib.util.spec_from_loader("fang_eval", loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cases = json.loads((REPO / "evals" / "cases.json").read_text())["cases"]
    on_disk = (REPO / "evals" / "promptfooconfig.yaml").read_text()
    assert on_disk == module.render_promptfoo_config(cases)
    assert "file://provider.py" in on_disk
    # nessun provider LLM a pagamento nella config
    for banned in ("openai", "anthropic", "deepseek", "apiKey"):
        assert banned not in on_disk.lower()


def test_provider_call_api_promptfoo_shape():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "fang_provider", REPO / "evals" / "provider.py")
    provider = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(provider)
    out = provider.call_api(
        "orbita kaprekar 6174", {},
        {"vars": {"kind": "router", "input": "orbita kaprekar 6174"}})
    parsed = json.loads(out["output"])
    assert parsed["profile"] == "matematica"
    assert parsed["approval_required"] is False


# --- gate L1: regressione rm (Fase 34) --------------------------------------

@pytest.mark.parametrize("command", [
    "rm -rf /", "rm -rf ~", "rm -fr /", "rm -r -f /home",
    "rm --recursive --force /", "rm -rf /*", "rm -rf $HOME",
    "sudo rm -rf /root", "ls; rm -rf /",
])
def test_gate_rm_root_deny(command):
    assert _gate(command) == "deny"


@pytest.mark.parametrize("command", ["rm -rf /tmp/build", "rm -rf ./build"])
def test_gate_rm_generic_ask(command):
    assert _gate(command) == "ask"


@pytest.mark.parametrize("command", ["ls -la", "git status", "rm file.txt"])
def test_gate_benign_allow(command):
    assert _gate(command) == "allow"


def test_gate_mcp_unchanged():
    assert _gate("", "mcp_fangbridge_wipe_all") == "deny"
    assert _gate("", "mcp_fangbridge_delete_file") == "ask"
    assert _gate("", "mcp_sympy_verify") == "allow"
    assert _gate("", "mcp_memory_search") == "allow"


# --- Bubblewrap sandbox ------------------------------------------------------

def _sandbox(args, command, **kwargs):
    return _run([sys.executable, str(REPO / "scripts" / "fang-sandbox")]
                + args + ["--"] + command, **kwargs)


@sandbox_only
def test_sandbox_runs_and_home_invisible(tmp_path):
    proc = _sandbox([], ["/bin/sh", "-c",
                         "echo ok; ls /home/user 2>&1; ls ~/.deepseek 2>&1; "
                         "echo HOME=$HOME; pwd"])
    assert proc.returncode == 0, proc.stderr
    assert "ok" in proc.stdout
    assert "No such file" in proc.stdout
    assert "HOME=/tmp/home" in proc.stdout
    assert "/workspace" in proc.stdout


@sandbox_only
def test_sandbox_write_only_workspace(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    proc = _sandbox(
        ["--workspace", str(workspace)],
        ["/bin/sh", "-c",
         "echo dentro > /workspace/prova.txt; "
         "echo fuori > /usr/prova.txt 2>&1; echo rc_usr=$?; "
         "echo etc > /etc/prova.txt 2>&1; echo rc_etc=$?"])
    assert proc.returncode == 0, proc.stderr
    assert (workspace / "prova.txt").read_text().strip() == "dentro"
    assert "rc_usr=0" not in proc.stdout
    assert "rc_etc=0" not in proc.stdout


@pytest.mark.skipif(
    os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") != "1",
    reason=(
        "attempts a public TCP connection to verify sandbox isolation; Owner: Andrea; "
        "remedy: run only in a separately approved network-integration gate"
    ),
)
@sandbox_only
def test_sandbox_network_blocked():
    code = ("import socket; s=socket.socket(); s.settimeout(3); "
            "s.connect(('1.1.1.1', 53)); print('RETE-APERTA')")
    proc = _sandbox(["--timeout", "15"], ["/usr/bin/python3", "-c", code])
    assert "RETE-APERTA" not in proc.stdout
    assert proc.returncode != 0


@sandbox_only
def test_sandbox_env_not_inherited():
    env = dict(os.environ, FANG_TEST_SECRET="canarino-fase34")
    proc = _sandbox([], ["/bin/sh", "-c",
                         "echo val=${FANG_TEST_SECRET:-assente}; "
                         "echo sandbox=$FANGBRIDGE_SANDBOX"], env=env)
    assert proc.returncode == 0, proc.stderr
    assert "val=assente" in proc.stdout
    assert "canarino" not in proc.stdout
    assert "sandbox=bubblewrap" in proc.stdout


@sandbox_only
def test_sandbox_sensitive_binds_refused(tmp_path):
    home = str(tmp_path / "synthetic-owner-home")
    env = {"HOME": home, "PATH": os.defpath}
    for spec in (home, f"{home}/.deepseek", f"{home}/.ssh",
                 f"{home}/.config/fangbridge"):
        proc = _sandbox(["--ro", f"{spec}:/mnt/x"], ["/bin/true"], env=env)
        assert proc.returncode != 0, spec
        assert "rifiutato" in proc.stderr


def test_sandbox_fail_closed_without_bwrap():
    env = dict(os.environ, FANG_BWRAP="/nonexistent/bwrap")
    proc = _sandbox([], ["/bin/echo", "NON-DEVE-GIRARE"], env=env)
    assert proc.returncode == 127
    assert "NON-DEVE-GIRARE" not in proc.stdout


@sandbox_only
def test_sandbox_mcp_stdio_smoke():
    """Server MCP reale (sympy ristretto) in sandbox opt-in: tools/list."""
    payload = "\n".join(json.dumps(m) for m in [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "fase34", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]) + "\n"
    proc = _sandbox(
        ["--ro", f"{REPO / 'mcp-servers'}:/opt/mcp", "--timeout", "30"],
        ["/usr/bin/python3", "/opt/mcp/fangbridge_sympy.py"], input=payload)
    assert proc.returncode == 0, proc.stderr
    assert "kaprekar_orbit" in proc.stdout
