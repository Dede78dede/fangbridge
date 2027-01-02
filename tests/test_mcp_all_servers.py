"""Keep the historical all-server inventory covered by the public offline suite."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SERVERS = [
    "fangbridge_a2a",
    "fangbridge_audit",
    "fangbridge_auth",
    "fangbridge_balance_manager",
    "fangbridge_chrome_manager",
    "fangbridge_circuit_breaker",
    "fangbridge_cli_orchestrator",
    "fangbridge_code",
    "fangbridge_code_agent",
    "fangbridge_code_quality",
    "fangbridge_consciousness",
    "fangbridge_contract",
    "fangbridge_cross",
    "fangbridge_cross_level",
    "fangbridge_dashboard",
    "fangbridge_db",
    "fangbridge_dbus_bridge",
    "fangbridge_diag",
    "fangbridge_doctor",
    "fangbridge_edge_mode",
    "fangbridge_embed_onnx",
    "fangbridge_embed_wasm",
    "fangbridge_engram_bridge",
    "fangbridge_epistemic",
    "fangbridge_error_boundary",
    "fangbridge_evo",
    "fangbridge_fireforget",
    "fangbridge_hands",
    "fangbridge_hotreload",
    "fangbridge_logging",
    "fangbridge_mcp_base",
    "fangbridge_mcp_generator",
    "fangbridge_memory",
    "fangbridge_memory_thin",
    "fangbridge_openfang_bridge",
    "fangbridge_optimizer",
    "fangbridge_orchestrator",
    "fangbridge_orchestrator_manager",
    "fangbridge_os",
    "fangbridge_planner",
    "fangbridge_policy",
    "fangbridge_pr_automation",
    "fangbridge_predictive",
    "fangbridge_prompt_optimizer",
    "fangbridge_rate_limiter",
    "fangbridge_router_thin",
    "fangbridge_sandbox",
    "fangbridge_security_scan",
    "fangbridge_semantic_router",
    "fangbridge_sentinel",
    "fangbridge_sequential",
    "fangbridge_session",
    "fangbridge_snapshot",
    "fangbridge_ssh_remote",
    "fangbridge_telegram_gateway",
    "fangbridge_tui_bridge",
    "fangbridge_tui_live",
    "fangbridge_unified",
    "fangbridge_unified_search",
    "fangbridge_websocket",
    "fangbridge_writer",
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


def test_historical_all_server_inventory_is_in_public_offline_coverage() -> None:
    covered = _public_offline_server_names()
    assert len(SERVERS) == len(set(SERVERS)), "historical server inventory contains duplicates"
    assert set(SERVERS) <= covered, sorted(set(SERVERS) - covered)
    assert all((ROOT / "mcp-servers" / f"{server}.py").is_file() for server in SERVERS)
