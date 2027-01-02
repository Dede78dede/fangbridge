"""Keep the historical final MCP inventory covered by the public offline suite."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL_SERVERS = [
    "fangbridge_code", "fangbridge_diag", "fangbridge_optimizer",
    "fangbridge_prompt_optimizer", "fangbridge_snapshot", "fangbridge_unified",
    "fangbridge_unified_search", "fangbridge_dashboard", "fangbridge_cross",
    "fangbridge_session", "fangbridge_mcp_base", "fangbridge_policy",
    "fangbridge_planner", "fangbridge_contract",
]

def _public_offline_server_names() -> set[str]:
    coverage_path = ROOT / "tests" / "test_mcp_full_coverage.py"
    tree = ast.parse(coverage_path.read_text(encoding="utf-8"), filename=str(coverage_path))
    names: set[str] = set()
    expected = {"MCP_STDIO_SERVERS", "PERSISTENT_LISTENERS"}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
        if targets & expected:
            names.update(ast.literal_eval(node.value))
    assert names, "public offline MCP coverage inventory is missing"
    return names


def test_historical_final_inventory_is_in_public_offline_coverage() -> None:
    covered = _public_offline_server_names()
    assert len(FINAL_SERVERS) == len(set(FINAL_SERVERS)), "final inventory contains duplicates"
    assert set(FINAL_SERVERS) <= covered, sorted(set(FINAL_SERVERS) - covered)
    assert all((ROOT / "mcp-servers" / f"{server}.py").is_file() for server in FINAL_SERVERS)
