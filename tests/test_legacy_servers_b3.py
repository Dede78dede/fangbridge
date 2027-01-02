"""Keep the historical batch-3 MCP inventory covered by the public offline suite."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVERS_B3 = [
    "fangbridge_db", "fangbridge_os", "fangbridge_cli_orchestrator",
    "fangbridge_ssh_remote", "fangbridge_telegram_gateway", "fangbridge_auth",
    "fangbridge_audit", "fangbridge_rate_limiter", "fangbridge_embed_wasm",
    "fangbridge_embed_onnx", "fangbridge_engram_bridge", "fangbridge_openfang_bridge",
    "fangbridge_mcp_generator", "fangbridge_pr_automation", "fangbridge_evo",
    "fangbridge_consciousness", "fangbridge_websocket", "fangbridge_tui_bridge",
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


def test_historical_batch3_inventory_is_in_public_offline_coverage() -> None:
    covered = _public_offline_server_names()
    assert len(SERVERS_B3) == len(set(SERVERS_B3)), "batch-3 inventory contains duplicates"
    assert set(SERVERS_B3) <= covered, sorted(set(SERVERS_B3) - covered)
    assert all((ROOT / "mcp-servers" / f"{server}.py").is_file() for server in SERVERS_B3)
