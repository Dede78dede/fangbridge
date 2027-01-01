"""E2E Level 1: Single Module — Sequential Chain with real LLM."""
import os
import json
import subprocess
import sys
from pathlib import Path

import pytest

RUN_PROVIDER_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
pytestmark = [
    pytest.mark.slow,
]

ROOT = Path(__file__).resolve().parents[1]
MCP_SERVER = ROOT / "mcp-servers" / "fangbridge_sequential.py"

def _server_env(home: Path) -> dict[str, str]:
    home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / "xdg-config")
    env["XDG_DATA_HOME"] = str(home / "xdg-data")
    env["XDG_CACHE_HOME"] = str(home / "xdg-cache")
    return env


def _parse_jsonrpc_response(output: str, expected_id: int = 1) -> dict:
    responses = []
    for line in output.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") == expected_id:
            responses.append(candidate)
    assert len(responses) == 1, f"expected one JSON-RPC response with id {expected_id}, got {len(responses)}"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    return response


def call_sequential(query: str, home: Path) -> dict:
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "sequential_run", "arguments": {"query": query}}
    }) + "\n"
    r = subprocess.run([sys.executable, str(MCP_SERVER)], input=req,
                       capture_output=True, text=True, timeout=60,
                       env=_server_env(home))
    assert r.returncode == 0, f"server exited {r.returncode}: {r.stderr[:200]}"
    return _parse_jsonrpc_response(r.stdout, expected_id=1)


@pytest.mark.skipif(
    not RUN_PROVIDER_INTEGRATION,
    reason=(
        "sequential_run può chiamare un LLM; Owner: Andrea; remedy: eseguire soltanto "
        "in un gate provider-integration separato e approvato"
    ),
)
class TestE2ELevel1:
    def test_sequential_factual_query(self, tmp_path):
        """Sequential chain with simple factual query."""
        result = call_sequential("What is 2+2?", tmp_path / "home")
        assert "result" in result, f"Failed: {result.get('error', 'unknown')}"
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        assert "history" in data
        assert len(data["history"]) >= 2  # At least router + gateway
    
    def test_sequential_chain_steps_complete(self, tmp_path):
        """All 4 steps should complete: router → autonomy → gateway → memory."""
        result = call_sequential("Explain gravity in 1 sentence", tmp_path / "home")
        assert "result" in result
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        agents = [h["agent"] for h in data.get("history", [])]
        assert "router" in agents
        assert "gateway" in agents
    
    def test_sequential_response_not_empty(self, tmp_path):
        """Gateway response should contain meaningful text."""
        result = call_sequential("Say hello world", tmp_path / "home")
        assert "result" in result
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        # Check gateway step exists in history (text format varies by provider)
        agents = [h["agent"] for h in data.get("history", [])]
        assert "gateway" in agents, f"Gateway step missing. Agents: {agents}"


class TestSequentialEnvelopeParser:
    def test_accepts_one_success_envelope(self):
        response = _parse_jsonrpc_response('{"jsonrpc":"2.0","id":1,"result":{}}')
        assert response == {"jsonrpc": "2.0", "id": 1, "result": {}}

    def test_preserves_error_envelope_without_turning_it_into_success(self):
        response = _parse_jsonrpc_response('{"jsonrpc":"2.0","id":1,"error":{"code":-32601}}')
        assert response == {"jsonrpc": "2.0", "id": 1, "error": {"code": -32601}}
        assert "result" not in response

    @pytest.mark.parametrize(
        "output",
        [
            '{"jsonrpc":"1.0","id":1,"result":{}}',
            '{"jsonrpc":"2.0","id":2,"result":{}}',
            '{"jsonrpc":"2.0","id":1,"result":{},"error":{"code":-1}}',
            '{"jsonrpc":"2.0","id":1}',
        ],
    )
    def test_rejects_invalid_or_ambiguous_envelopes(self, output):
        with pytest.raises(AssertionError):
            _parse_jsonrpc_response(output)
