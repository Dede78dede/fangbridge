"""Offline syntax coverage for the public MCP server sources.

The former test imported modules from a developer-local deployment directory
and swallowed import failures. These cases compile the corresponding versioned
checkout sources without executing import-time filesystem or service setup.
"""
from pathlib import Path

import pytest


_PUBLIC_MCP_MODULES = (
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
    "fangbridge_distillation",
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
    "fangbridge_mixture",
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
    "fangbridge_roma",
    "fangbridge_router_thin",
    "fangbridge_sandbox",
    "fangbridge_security_scan",
    "fangbridge_semantic_router",
    "fangbridge_sentinel",
    "fangbridge_sequential",
    "fangbridge_session",
    "fangbridge_snapshot",
    "fangbridge_ssh_remote",
    "fangbridge_systemops",
    "fangbridge_telegram_gateway",
    "fangbridge_tui_bridge",
    "fangbridge_tui_live",
    "fangbridge_unified",
    "fangbridge_unified_search",
    "fangbridge_websocket",
    "fangbridge_wikillm",
    "fangbridge_writer",
)


@pytest.mark.parametrize("module_name", _PUBLIC_MCP_MODULES)
def test_public_mcp_server_source_compiles(module_name):
    """Each tracked server source is present and syntactically valid."""
    source_path = Path(__file__).resolve().parents[1] / "mcp-servers" / f"{module_name}.py"
    source = source_path.read_text(encoding="utf-8")
    compile(source, str(source_path), "exec")
