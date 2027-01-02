"""Offline unit tests for the public llm_gateway JSON-RPC dispatcher."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATEWAY_PATH = ROOT / "mcp-servers" / "llm_gateway.py"
_CREDENTIAL_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH")


def _assert_envelope(response: dict[str, Any], expected_id: int, expected_member: str) -> dict[str, Any]:
    assert isinstance(response, dict)
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    assert expected_member in response
    return response[expected_member]


@pytest.fixture
def llm_gateway_module(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """Load the handler without reading a real home directory or optional secrets module."""
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in tuple(os.environ):
        if any(marker in name.upper() for marker in _CREDENTIAL_ENV_MARKERS):
            monkeypatch.delenv(name, raising=False)

    secrets_stub = types.ModuleType("fangbridge_secrets")
    logging_stub = types.ModuleType("fangbridge_logging")
    logging_stub.info = lambda *args, **kwargs: None
    metrics_stub = types.ModuleType("fang_metrics")
    metrics_stub.timed = None
    monkeypatch.setitem(sys.modules, "fangbridge_secrets", secrets_stub)
    monkeypatch.setitem(sys.modules, "fangbridge_logging", logging_stub)
    monkeypatch.setitem(sys.modules, "fang_metrics", metrics_stub)
    monkeypatch.syspath_prepend(str(GATEWAY_PATH.parent))

    spec = importlib.util.spec_from_file_location("fangbridge_llm_gateway_offline", GATEWAY_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_tools_list_dispatch_is_offline(
    llm_gateway_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_probe() -> None:
        pytest.fail("tools/list must not call the connectivity probe")

    monkeypatch.setattr(llm_gateway_module, "is_online", unexpected_probe)
    response: Any = llm_gateway_module._handle_impl(
        {"jsonrpc": "2.0", "id": 7, "method": "tools/list", "params": {}}
    )

    result = _assert_envelope(response, 7, "result")
    tool_names = {tool["name"] for tool in result["tools"]}
    assert {"llm_gateway_call", "llm_gateway_status", "llm_gateway_free_status"} <= tool_names


def test_gateway_status_dispatch_with_stubbed_connectivity(
    llm_gateway_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[bool] = []

    def offline_probe() -> bool:
        calls.append(True)
        return False

    monkeypatch.setattr(llm_gateway_module, "is_online", offline_probe)
    response: Any = llm_gateway_module._handle_impl(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {"name": "llm_gateway_status", "arguments": {}},
        }
    )

    result = _assert_envelope(response, 9, "result")
    assert result.get("isError") is not True
    status = json.loads(result["content"][0]["text"])
    assert status["online"] is False
    assert calls == [True]


def test_gateway_free_status_dispatch_offline(
    llm_gateway_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    class StubQuotaBook:
        def remaining(self, key: str) -> int:
            return 2

    def unexpected_probe() -> None:
        pytest.fail("free-status must not call the connectivity probe")

    monkeypatch.setattr(llm_gateway_module, "_quota_book", lambda: StubQuotaBook())
    monkeypatch.setattr(llm_gateway_module, "is_online", unexpected_probe)
    response: Any = llm_gateway_module._handle_impl(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {"name": "llm_gateway_free_status", "arguments": {}},
        }
    )

    result = _assert_envelope(response, 11, "result")
    assert result.get("isError") is not True
    status = json.loads(result["content"][0]["text"])
    assert status["gemini"]["remaining"] == 2


def test_unknown_gateway_tool_returns_direct_method_not_found_error(
    llm_gateway_module: ModuleType,
) -> None:
    response: Any = llm_gateway_module._handle_impl(
        {
            "jsonrpc": "2.0",
            "id": 13,
            "method": "tools/call",
            "params": {"name": "unknown_synthetic_tool", "arguments": {}},
        }
    )

    error = _assert_envelope(response, 13, "error")
    assert error == {"code": -32601, "message": "Not found"}


@pytest.mark.parametrize(
    "response",
    [
        {"jsonrpc": "1.0", "id": 1, "result": {}},
        {"jsonrpc": "2.0", "id": 2, "result": {}},
        {"jsonrpc": "2.0", "id": 1, "result": {}, "error": {"code": -1}},
        {"jsonrpc": "2.0", "id": 1},
    ],
)
def test_envelope_assertion_rejects_invalid_responses(response: dict[str, Any]) -> None:
    with pytest.raises(AssertionError):
        _assert_envelope(response, 1, "result")
