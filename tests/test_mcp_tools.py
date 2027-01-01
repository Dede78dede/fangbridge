"""Exact offline replacements for the legacy first-tool deployment smoke."""
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

SERVER_FIRST_TOOL = {
    "fangbridge_db": "__key__",
    "fangbridge_diag": "fangbridge_diag",
    "fangbridge_memory_thin": "memory_store",
    "fangbridge_router_thin": "classify",
    "fangbridge_sequential": "sequential_run",
}

LEGACY_FIRST_TOOL_CONTRACTS = {
    "fangbridge_db": (
        "tests/test_mcp_real_coverage.py",
        "test_historic_callsite_has_exact_expected_rpc_error",
        {"server": "fangbridge_db", "tool": "__key__"},
    ),
    "fangbridge_diag": (
        "tests/test_mcp_sweep_contracts.py",
        "test_fangbridge_diag_dispatch_uses_synthetic_probe_result",
        {},
    ),
    "fangbridge_memory_thin": (
        "tests/test_mcp_real_coverage.py",
        "test_memory_thin_wrapper_uses_fake_before_module_import",
        {},
    ),
    "fangbridge_router_thin": (
        "tests/test_mcp_sweep_contracts.py",
        "test_classify_uses_exact_synthetic_router_result",
        {},
    ),
    "fangbridge_sequential": (
        "tests/test_mcp_sweep_contracts.py",
        "test_sequential_run_uses_synthetic_chain_and_exact_payload",
        {},
    ),
}


class TestMCPTools:
    @pytest.mark.parametrize(
        "server,tool",
        SERVER_FIRST_TOOL.items(),
        ids=[f"{server}-{tool}" for server, tool in SERVER_FIRST_TOOL.items()],
    )
    def test_legacy_first_tool_has_active_offline_contract(self, server, tool, request):
        assert LEGACY_FIRST_TOOL_CONTRACTS.keys() == SERVER_FIRST_TOOL.keys()
        assert SERVER_FIRST_TOOL[server] == tool
        path, name, parameters = LEGACY_FIRST_TOOL_CONTRACTS[server]
        matches = []
        for item in request.session.items:
            item_path = Path(item.path).resolve().relative_to(REPOSITORY_ROOT).as_posix()
            if item_path != path or item.originalname != name:
                continue
            callspec = getattr(item, "callspec", None)
            actual_parameters = callspec.params if callspec is not None else {}
            if all(actual_parameters.get(key) == value for key, value in parameters.items()):
                matches.append(item)
        assert len(matches) == 1, (
            f"{server}/{tool} must resolve to one exact offline case: "
            f"{path}::{name} with {parameters}; got {len(matches)}"
        )
        item = matches[0]
        assert item.get_closest_marker("skip") is None, f"{item.nodeid} is skipped"
        assert item.get_closest_marker("skipif") is None, f"{item.nodeid} is conditional"
        assert item.get_closest_marker("xfail") is None, f"{item.nodeid} is xfailed"
