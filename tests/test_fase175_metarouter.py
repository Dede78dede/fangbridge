"""Fase175 — meta-router ibrido MCP shadow su Capability Atlas."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "mcp-servers/fangbridge_metarouter.py"


def _module():
    spec = importlib.util.spec_from_file_location("fang_metarouter", SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Client:
    def __init__(self, tmp_path):
        env = {**os.environ,
               "FANGBRIDGE_ATLAS_STATE": str(tmp_path / "session.json")}
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, text=True, env=env, cwd=ROOT)
        self.rid = 0

    def call(self, method, params=None):
        self.rid += 1
        self.proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": self.rid, "method": method,
             "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())

    def tool(self, name, args=None):
        resp = self.call("tools/call", {"name": name, "arguments": args or {}})
        assert "result" in resp, resp
        return json.loads(resp["result"]["content"][0]["text"])

    def pss_mb(self):
        rollup = Path(f"/proc/{self.proc.pid}/smaps_rollup")
        if rollup.exists():
            for line in rollup.read_text().splitlines():
                if line.startswith("Pss:"):
                    return int(line.split()[1]) / 1024
        for line in Path(f"/proc/{self.proc.pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
        raise AssertionError("PSS/RSS non misurabile")

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)


def test_initialize_tools_schema_status_search_show_plan(tmp_path):
    c = Client(tmp_path)
    try:
        init = c.call("initialize", {"protocolVersion": "2025-11-25"})
        assert init["result"]["serverInfo"]["name"] == "fangbridge-metarouter"
        tools = c.call("tools/list")["result"]["tools"]
        assert [t["name"] for t in tools] == [
            "fang_search", "fang_show", "fang_plan", "fang_use", "fang_status"]
        chars = len(json.dumps(tools, separators=(",", ":"),
                               ensure_ascii=False))
        assert chars / 4 < 700, f"schema {chars} chars ~{chars/4} token"
        status = c.tool("fang_status")
        assert status["state"] == "shadow"
        assert status["counts"]["capabilities"] == len(json.loads((ROOT / "config/tool-catalog.json").read_text())["entries"])
        assert status["counts"]["components"] == len(json.loads((ROOT / "config/component-state.json").read_text())["components"])
        assert status["counts"]["mcp_profiles"] == 13
        assert sorted(status["runtime_servers"]) == [
            "Engram", "codebase-memory", "fangbridge-contract"]
        assert c.pss_mb() < 80, f"PSS {c.pss_mb():.1f}MB"
        found = c.tool("fang_search", {"q": "sympy matematica locale"})
        assert 1 <= len(found["cards"]) <= 3
        assert "sympy-local" in [x["id"] for x in found["cards"]]
        shown = c.tool("fang_show", {"id": "metarouter-mcp"})
        assert shown["ok"] and shown["card"]["state"] == "shadow"
        plan = c.tool("fang_plan", {"id": "sympy-local",
                                    "data_class": "internal"})
        assert plan["decision"] == "needs_operator_ok"
        assert plan["scope"] == "task" and plan["promotion"] == "none"
    finally:
        c.close()


def test_use_gates_secret_and_sympy_ok(tmp_path):
    c = Client(tmp_path)
    try:
        c.call("initialize", {})
        denied = c.tool("fang_use", {"id": "sympy-local",
                                     "data_class": "internal",
                                     "args": ["x+x"]})
        assert denied["decision"] == "needs_operator_ok" and not denied["ok"]
        for operator_ok in (True, False):  # SECRET web: deny vince sempre
            secret = c.tool("fang_use", {"id": "wolfram-public",
                                         "data_class": "secret",
                                         "operator_ok": operator_ok,
                                         "args": ["integrate x"]})
            assert secret["decision"] == "deny" and not secret["ok"], secret
        ok = c.tool("fang_use", {"id": "sympy-local",
                                 "data_class": "internal",
                                 "operator_ok": True, "args": ["x+x"],
                                 "timeout": 30})
        assert ok["ok"] and "2*x" in json.dumps(ok), ok
        assert ok["output_truncated"] is False
        assert ok["output_cap_chars"] == 8000
    finally:
        c.close()


def test_args_validation_output_cap_timeout_cap():
    mod = _module()
    assert "error" in mod.handler("fang_use", {"id": "sympy-local"})
    assert "error" in mod.handler("fang_use", {
        "id": "sympy-local", "data_class": "internal", "shell": "id"})
    assert "error" in mod.handler("fang_use", {
        "id": "sympy-local", "data_class": "internal",
        "args": ["a"] * 5})
    assert "error" in mod.handler("fang_use", {
        "id": "sympy-local", "data_class": "internal",
        "args": ["x" * 501]})
    assert "error" in mod.handler("fang_use", {
        "id": "sympy-local", "data_class": "internal",
        "args": ["api_key=should-not-echo"]})
    assert "error" in mod.handler("fang_search", {"q": ""})
    gate = mod._gate_args({"id": "sympy-local", "data_class": "internal",
                           "timeout": 9999}, with_use=True)
    assert gate["timeout"] == 60 and gate["timeout_capped"] is True
    state = {"truncated": False}
    out = mod._truncate({"output": "y" * 9000, "argv": ["secret"]}, state)
    assert len(out["output"]) == 8000 and state["truncated"] is True
    assert "argv" not in out


def test_catalog_component_profile_skill_shadow():
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    entry = {e["id"]: e for e in catalog["entries"]}["metarouter-mcp"]
    assert entry["state"] == "shadow" and entry["schema_tokens"] < 700
    comps = json.loads((ROOT / "config/component-state.json").read_text())
    comp = {x["id"]: x for x in comps["components"]}["metarouter-mcp"]
    assert comp["state"] == "shadow"
    profile = json.loads((ROOT / "config/examples/mcp-profiles"
                          "/metarouter.json").read_text())
    assert list(profile["servers"]) == ["fangbridge-metarouter"]
    core_lite = json.loads((ROOT / "config/examples/mcp-profiles"
                            "/core-lite.json").read_text())
    assert "fangbridge-metarouter" not in core_lite["servers"]
    skill = (ROOT / "skills/fangbridge-metarouter/SKILL.md").read_text()
    for needle in ("fang_search", "fang_use", "Quando NON usarlo",
                   "Full-access", "Blocked", "fang-capability", "Rollback"):
        assert needle in skill, needle
    for doc in ("173", "174", "175"):
        assert list((ROOT / "docs").glob(f"{doc}-*.md")), doc
