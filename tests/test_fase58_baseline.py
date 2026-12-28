"""Test minimo Fase 58 C0: aggregatori baseline (offline, stdlib, sola lettura).

Carica ``scripts/fang-fase58-baseline`` (senza estensione .py) come sorgente
Python, come già fa il test Fase 55 per lo script lowram. Nessuna rete,
nessuna dipendenza terze parti.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sqlite3
from importlib.machinery import SourceFileLoader

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "fang-fase58-baseline"


def _load():
    loader = SourceFileLoader("fang_fase58_baseline", str(SCRIPT))
    spec = importlib.util.spec_from_loader("fang_fase58_baseline", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_profile_servers_counts(tmp_path):
    fb = _load()
    prof_dir = tmp_path / "mcp-profiles"
    prof_dir.mkdir()
    (prof_dir / "core-lite.json").write_text(json.dumps({"servers": {"a": {}, "b": {}}}))
    (prof_dir / "web.json").write_text(json.dumps({"servers": {"c": {}}}))
    (prof_dir / "not-json.txt").write_text("skip me")
    out = fb.profile_servers(repo=str(tmp_path))
    assert out == {"core-lite": ["a", "b"], "web": ["c"]}


def test_ledger_aggregates(tmp_path):
    fb = _load()
    logs = tmp_path / "logs"
    logs.mkdir()
    db = logs / "free-pool-contract-ledger.sqlite3"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE calls (provider TEXT, alias TEXT, status TEXT, outcome TEXT)")
    con.execute("CREATE TABLE breakers (provider TEXT, open_until TEXT)")
    con.executemany(
        "INSERT INTO calls VALUES (?,?,?,?)",
        [
            ("groq", "maintenance", "200", "success"),
            ("groq", "maintenance", "200", "success"),
            ("context7", "web", "406", "error"),
        ],
    )
    con.commit()
    con.close()
    out = fb.ledger(repo=str(tmp_path))
    assert out["n_calls"] == 3
    assert out["providers"] == {"groq": 2, "context7": 1}
    assert out["outcomes"] == {"success": 2, "error": 1}
    assert out["n_breakers"] == 0


def test_late_usage_unknown(tmp_path):
    fb = _load()
    sessions = tmp_path / ".late-usage"
    sessions.mkdir()
    (sessions / "x.json").write_text(json.dumps({
        "records": [
            {"usage": {"input_tokens": 100, "output_tokens": 10,
                       "prompt_cache_hit_tokens": 90, "prompt_cache_miss_tokens": 10,
                       "reasoning_tokens": 5},
             "route": {"model": "deepseek-v4-pro", "provider": "deepseek"},
             "settlement": {"coverage": "reported"}},
            {"usage": {"input_tokens": 0, "output_tokens": 0},
             "route": {"model": "deepseek-v4-pro", "provider": "deepseek"},
             "settlement": {"coverage": "missing"},
             "reason": "request_outcome_unknown"},
        ]
    }))
    out = fb.late_usage(sessions=str(tmp_path))
    assert out["n_records"] == 2
    assert out["outcome_unknown"] == 1
    assert out["outcome_unknown_pct"] == 50.0
    assert out["input_tokens"]["sum"] == 100
