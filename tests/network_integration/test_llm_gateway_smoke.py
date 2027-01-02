"""Opt-in subprocess smoke tests for llm_gateway's public connectivity probes."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATEWAY_PATH = ROOT / "mcp-servers" / "llm_gateway.py"
RUN_NETWORK_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
_CREDENTIAL_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH")

_GATEWAY_RUNNER = """
import runpy
import sys
import types
from pathlib import Path

sys.modules["fangbridge_secrets"] = types.ModuleType("fangbridge_secrets")
logging_stub = types.ModuleType("fangbridge_logging")
logging_stub.info = lambda *args, **kwargs: None
sys.modules["fangbridge_logging"] = logging_stub
metrics_stub = types.ModuleType("fang_metrics")
metrics_stub.timed = None
sys.modules["fang_metrics"] = metrics_stub
script = sys.argv[1]
repo = Path(script).resolve().parents[1]
sys.path.insert(0, str(repo / "src"))
sys.argv = [script]
runpy.run_path(script, run_name="__main__")
"""

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(
        not RUN_NETWORK_INTEGRATION,
        reason=(
            "requires public connectivity probes; Owner: Andrea; remedy: run only in a "
            "separately approved network-integration gate"
        ),
    ),
]


def _success_result(response: dict, expected_id: int) -> dict:
    assert isinstance(response, dict)
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    assert "result" in response
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    return result


class TestLLMGatewayNetworkIntegration:
    def test_legacy_tools_list_subprocess(self, tmp_path: Path) -> None:
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        response = self._run_gateway(request, tmp_path)

        result = _success_result(response, 1)
        assert {tool["name"] for tool in result["tools"]} >= {
            "llm_gateway_call",
            "llm_gateway_status",
        }

    def test_legacy_status_subprocess(self, tmp_path: Path) -> None:
        request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "llm_gateway_status", "arguments": {}},
        }
        response = self._run_gateway(request, tmp_path)

        result = _success_result(response, 2)
        status = json.loads(result["content"][0]["text"])
        assert isinstance(status["online"], bool)

    def test_free_status_subprocess(self, tmp_path: Path) -> None:
        request = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "llm_gateway_free_status", "arguments": {}},
        }
        response = self._run_gateway(request, tmp_path)

        result = _success_result(response, 3)
        status = json.loads(result["content"][0]["text"])
        assert "gemini" in status

    @staticmethod
    def _run_gateway(request: dict, tmp_path: Path) -> dict:
        env = {
            name: value
            for name, value in os.environ.items()
            if not any(marker in name.upper() for marker in _CREDENTIAL_ENV_MARKERS)
        }
        env["HOME"] = str(tmp_path)
        completed = subprocess.run(
            ["python3", "-c", _GATEWAY_RUNNER, str(GATEWAY_PATH)],
            input=json.dumps(request) + "\n",
            capture_output=True,
            text=True,
            timeout=30,
            cwd=ROOT,
            env=env,
        )
        assert completed.returncode == 0, completed.stderr[:500]
        responses = []
        for line in completed.stdout.splitlines():
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict) and candidate.get("id") == request.get("id"):
                responses.append(candidate)
        assert len(responses) == 1, (
            f"gateway returned {len(responses)} responses for id {request.get('id')}: "
            f"{completed.stderr[:500]}"
        )
        return responses[0]
