"""Fase 38: benchmark Serena read-only vs codebase-memory.

Serena non installata su local-host (blocco registrato con evidenza in
docs/58 e REGISTRO-SCARTI): questi test proteggono la baseline
riproducibile e le condizioni di sicurezza dichiarate, senza
richiedere il binario codebase-memory ne' Serena.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark():
    spec = importlib.util.spec_from_file_location(
        "benchmark_codebase_memory",
        ROOT / "scripts" / "benchmark_codebase_memory.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_benchmark_has_10_to_15_tasks():
    bench = _load_benchmark()
    assert 10 <= len(bench.TASKS) <= 15
    names = [name for name, _, _, _ in bench.TASKS]
    assert len(names) == len(set(names))


def test_benchmark_uses_only_read_only_tools():
    bench = _load_benchmark()
    forbidden = {"index_repository", "delete_project", "manage_adr",
                 "ingest_traces", "execute_shell_command",
                 "replace_symbol_body", "rename_symbol", "serena_repl"}
    assert bench.READ_ONLY_TOOLS.isdisjoint(forbidden)
    allowed = {"search_graph", "search_code", "get_code_snippet",
               "trace_path", "get_architecture", "get_graph_schema",
               "query_graph"}
    assert bench.READ_ONLY_TOOLS.issubset(allowed)


def test_serena_block_and_safety_conditions_recorded():
    report = (ROOT / "docs" / "58-fase38-serena-benchmark.md").read_text()
    for needle in ("REPL", "read_only", "SERENA_USAGE_REPORTING",
                   "dashboard", "uvx", "pyright", "codebase-memory",
                   "Nessun push"):
        assert needle in report, needle
    registro = (ROOT / "docs" / "REGISTRO-SCARTI.md").read_text()
    assert "Fase 38" in registro and "Serena" in registro
    scheda = (ROOT / "docs" / "esperimenti" / "README.md").read_text()
    assert "serena-readonly" in scheda and "Fase 38" in scheda
