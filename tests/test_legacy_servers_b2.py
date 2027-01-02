"""Keep the historical batch-2 MCP inventory covered by the public offline suite."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVERS_B2 = [
    "fangbridge_code_agent", "fangbridge_code_quality", "fangbridge_security_scan",
    "fangbridge_hands", "fangbridge_hotreload", "fangbridge_edge_mode",
    "fangbridge_fireforget", "fangbridge_cross_level", "fangbridge_sandbox",
    "fangbridge_doctor", "fangbridge_planner", "fangbridge_writer",
    "fangbridge_optimizer", "fangbridge_contract", "fangbridge_policy",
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


def test_historical_batch2_inventory_is_in_public_offline_coverage() -> None:
    covered = _public_offline_server_names()
    assert len(SERVERS_B2) == len(set(SERVERS_B2)), "batch-2 inventory contains duplicates"
    assert set(SERVERS_B2) <= covered, sorted(set(SERVERS_B2) - covered)
    assert all((ROOT / "mcp-servers" / f"{server}.py").is_file() for server in SERVERS_B2)
