"""Explicit opt-in provider integration test for the public llm_gateway."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATEWAY_PATH = ROOT / "mcp-servers" / "llm_gateway.py"
RUN_PROVIDER_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"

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
        not RUN_PROVIDER_INTEGRATION,
        reason=(
            "requires explicit provider integration opt-in; Owner: Andrea; remedy: run only "
            "in a separately approved provider gate with the required API key"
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


def test_gemini_call_provider_integration(tmp_path: Path) -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        pytest.skip(
            "requires GEMINI_API_KEY; Owner: Andrea; remedy: run only through the separately "
            "approved provider-integration gate with its configured credential"
        )

    env_names = (
        "PATH",
        "PYTHONPATH",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
    )
    env = {name: os.environ[name] for name in env_names if name in os.environ}
    env["HOME"] = str(tmp_path)
    env["GEMINI_API_KEY"] = api_key

    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "llm_gateway_call",
            "arguments": {"prompt": "One word: test", "provider": "gemini"},
        },
    }
    completed = subprocess.run(
        ["python3", "-c", _GATEWAY_RUNNER, str(GATEWAY_PATH)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=60,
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
        if isinstance(candidate, dict) and candidate.get("id") == 1:
            responses.append(candidate)
    assert len(responses) == 1, (
        f"gateway returned {len(responses)} responses for id 1: {completed.stderr[:500]}"
    )
    result = json.loads(_success_result(responses[0], 1)["content"][0]["text"])
    assert result.get("text")
