"""Fase 41: export JSONL schema OTel GenAI, off di default, zero contenuti.

Stdlib-only. Canarino: prompt/segreti/testi in campi non-allowlist (e
anche in campi allowlist come identificatori) non devono mai comparire
nell'export.
"""
from __future__ import annotations

import json
import os
import pathlib
import stat
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.utils import otel_genai  # noqa: E402

CANARY = "CANARY-SECRET-9f27d1"
PROMPT = "prompt-canarino-mai-esportare-41"
TS = "2026-12-22T01:00:00+01:00"


def test_mapping_gateway_turn_routing():
    gw = otel_genai.map_record("gateway-router-metrics", {
        "ts": TS, "server": "llm-gateway", "tool": "chat_complete",
        "provider": "deepseek", "model": "deepseek-v4-pro",
        "latency_ms": 250.0, "ok": True, "tokens": 123, "cost": 0.01})
    assert gw["schema"] == "fangbridge.otel-genai/1"
    assert gw["name"] == "execute_tool chat_complete"
    assert gw["attributes"]["gen_ai.operation.name"] == "execute_tool"
    assert gw["attributes"]["gen_ai.provider.name"] == "deepseek"
    assert gw["attributes"]["gen_ai.request.model"] == "deepseek-v4-pro"
    assert gw["attributes"]["fangbridge.usage.total_tokens"] == 123
    assert gw["end_time_unix_nano"] - gw["start_time_unix_nano"] == 250_000_000
    assert gw["status"] == {"code": "ok"} and gw["events"] == []

    turn = otel_genai.map_record("turn_usage", {
        "ts": "2026-12-22T01:00:00", "event": "turn_end",
        "model": "deepseek-v4-pro", "duration_ms": 1000, "mode": "ACT",
        "input_tokens": 100, "output_tokens": 40, "cache_hit": 10,
        "cost_usd": 0.02, "tool_calls": 3})
    assert turn["attributes"]["gen_ai.operation.name"] == "chat"
    assert turn["attributes"]["gen_ai.usage.input_tokens"] == 100
    assert turn["attributes"]["gen_ai.usage.output_tokens"] == 40

    sub = otel_genai.map_record("turn_usage", {
        "ts": TS, "event": "subagent_spawn", "model": "m",
        "duration_ms": 5, "agent": "explorer",
        "usage": {"input_tokens": 7, "output_tokens": 1, "prompt": PROMPT}})
    assert sub["attributes"]["gen_ai.operation.name"] == "invoke_agent"
    assert sub["attributes"]["gen_ai.agent.name"] == "explorer"
    assert sub["attributes"]["gen_ai.usage.input_tokens"] == 7
    assert PROMPT not in json.dumps(sub)

    routing = otel_genai.map_record("routing_decisions", {
        "ts": TS, "prompt_len": 42, "provider": "deepseek",
        "latency_ms": 3, "success": False, "method": "static",
        "features": {"testo": PROMPT}})
    assert routing["attributes"]["fangbridge.prompt.length_chars"] == 42
    assert routing["attributes"]["error.type"] == "routing_error"
    assert routing["status"] == {"code": "error"}
    assert PROMPT not in json.dumps(routing)


def test_mapping_proactive_audit_mcp():
    pro = otel_genai.map_record("proactive-proposals", {
        "ts": TS, "profile": "coding", "servers": ["a", "b"],
        "category": "A", "status": "promoted", "confidence": 0.9,
        "outcome": "proposed"})
    assert pro["attributes"]["gen_ai.operation.name"] == \
        "fangbridge.proactive_proposal"
    assert pro["attributes"]["fangbridge.proactive.servers"] == ["a", "b"]
    assert pro["status"] == {"code": "unset"}

    audit = otel_genai.map_record("negation-audit", {
        "ts": TS, "livello": "L1", "canale": "locale", "tool": "shell_exec",
        "decisione": "deny", "regola": "destructive", "sessione": "sess-xyz"})
    assert audit["attributes"]["fangbridge.policy.decision"] == "deny"
    assert audit["status"] == {"code": "error"}
    conv = audit["attributes"]["gen_ai.conversation.id"]
    assert len(conv) == 32 and "sess-xyz" not in json.dumps(audit)

    mcp = otel_genai.map_record("mcp_calls", {
        "ts": TS, "server": "memory", "method": "tools/call",
        "tool": "search", "success": False, "latency_ms": 9,
        "error": f"boom {CANARY} {PROMPT}", "tokens": 0})
    assert mcp["attributes"]["error.type"] == "tool_error"
    dumped = json.dumps(mcp)
    assert CANARY not in dumped and PROMPT not in dumped and "boom" not in dumped


def test_canarino_campi_extra_e_identificatori():
    # Campi non-allowlist scartati; segreti dentro identificatori scrubati.
    for source in otel_genai.SOURCES:
        row = {"ts": TS, "prompt": PROMPT, "content": PROMPT,
               "api_key": CANARY, "message": PROMPT,
               "tool": f"tool {CANARY}", "model": CANARY,
               "provider": CANARY, "server": CANARY, "profile": CANARY,
               "sessione": CANARY, "regola": CANARY, "event": "turn_end"}
        dumped = json.dumps(otel_genai.map_record(source, row))
        assert CANARY not in dumped, source
        assert PROMPT not in dumped, source


def test_off_di_default_e_env(tmp_path, monkeypatch):
    monkeypatch.delenv(otel_genai.ENV_FLAG, raising=False)
    assert otel_genai.export_enabled({}) is False
    assert otel_genai.export_enabled({otel_genai.ENV_FLAG: "1"}) is True
    out = tmp_path / "out.jsonl"
    with pytest.raises(PermissionError):
        otel_genai.export(tmp_path, out)
    assert not out.exists()  # spento = nessun file, non file vuoto
    with pytest.raises(ValueError):
        otel_genai.export(tmp_path, out, sources=["ignota"], enabled=True)


def test_export_file_0600_deterministico_e_limit(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "turn_usage.jsonl").write_text("\n".join([
        json.dumps({"ts": TS, "event": "turn_end", "model": "m",
                    "duration_ms": 1, "input_tokens": 1,
                    "output_tokens": 2, "prompt": PROMPT}),
        "riga-non-json",
        json.dumps({"ts": "non-una-data", "event": "turn_end"}),
        json.dumps({"ts": TS, "event": "turn_end", "model": "m",
                    "duration_ms": 2}),
    ]) + "\n", encoding="utf-8")
    out = tmp_path / "sub" / "otel.jsonl"
    stats = otel_genai.export(logs, out, sources=["turn_usage"], enabled=True)
    assert stats["exported"] == 2
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    text = out.read_text(encoding="utf-8")
    assert PROMPT not in text
    records = [json.loads(line) for line in text.splitlines()]
    assert all(r["schema"] == otel_genai.SCHEMA for r in records)
    # Deterministico: stesso input, stessi trace/span id.
    out2 = tmp_path / "otel2.jsonl"
    otel_genai.export(logs, out2, sources=["turn_usage"], enabled=True)
    assert out2.read_text(encoding="utf-8") == text
    # Limit per sorgente.
    stats = otel_genai.export(logs, out2, sources=["turn_usage"],
                              limit_per_source=1, enabled=True)
    assert stats["exported"] == 1


def test_cli_off_e_on(tmp_path):
    cli = ROOT / "scripts" / "fang-otel-export"
    env = {k: v for k, v in os.environ.items() if k != otel_genai.ENV_FLAG}
    out = tmp_path / "cli.jsonl"
    off = subprocess.run([sys.executable, str(cli), "--out", str(out),
                          "--logs-dir", str(tmp_path)],
                         capture_output=True, text=True, env=env)
    assert off.returncode == 2 and not out.exists()
    listed = subprocess.run([sys.executable, str(cli), "--list-sources"],
                            capture_output=True, text=True, env=env)
    assert listed.returncode == 0 and "turn_usage" in listed.stdout
    on = subprocess.run([sys.executable, str(cli), "--enable",
                         "--out", str(out), "--logs-dir", str(tmp_path)],
                        capture_output=True, text=True, env=env)
    assert on.returncode == 0 and out.exists()
    assert json.loads(on.stdout)["schema"] == otel_genai.SCHEMA


def test_nessuna_dipendenza_opentelemetry():
    for rel in ("src/fangbridge/utils/otel_genai.py", "scripts/fang-otel-export"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "import opentelemetry" not in text
        assert "from opentelemetry" not in text
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "opentelemetry" not in pyproject.lower()
