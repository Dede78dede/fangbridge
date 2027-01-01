"""Tests for FangBridge Semantic Router."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "mcp-servers"  # Fase148 hermetic


def _run_server(server, request, timeout=10):
    with tempfile.TemporaryDirectory(prefix="fangbridge-router-home-") as home:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": home,
            "PYTHONPATH": str(ROOT / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        return subprocess.run(
            [sys.executable, str(BASE / f"{server}.py")],
            input=request + "\n",
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            cwd=ROOT,
        )


def _result_envelope(completed):
    assert completed.returncode == 0, completed.stderr[:200]
    responses = []
    for line in completed.stdout.splitlines():
        try:
            response = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(response, dict) and response.get("id") == 1:
            responses.append(response)
    assert len(responses) == 1, f"expected one JSON-RPC response, got {len(responses)}"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    assert "error" not in response, f"JSON-RPC error: {response['error']}"
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    return result


def call_tool(server, tool, args=None):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    result = _result_envelope(_run_server(server, req))
    content = result.get("content")
    assert isinstance(content, list) and content
    assert isinstance(content[0], dict) and isinstance(content[0].get("text"), str)
    payload = json.loads(content[0]["text"])
    assert isinstance(payload, dict)
    return payload

def test_router_classify():
    """Test router classify returns valid domain."""
    result = call_tool("fangbridge_semantic_router", "classify", {"query":"test query"})
    domains = {"code", "reasoning", "factual", "creative", "fast", "general"}
    assert result["domain"] in domains
    assert set(result["scores"]) == domains
    assert all(isinstance(score, (int, float)) for score in result["scores"].values())

def test_router_compare():
    """Test router compare works."""
    result = call_tool("fangbridge_semantic_router", "compare", {"query":"test"})
    assert set(result["domains"]) == {"code", "reasoning", "factual", "creative", "general"}
    assert all(isinstance(score, (int, float)) for score in result["domains"].values())

def test_router_tools_list():
    """Test tools/list returns 2 tools."""
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
    r = _run_server("fangbridge_semantic_router", req, timeout=6)
    result = _result_envelope(r)
    tools = result.get("tools")
    assert isinstance(tools, list)
    assert {tool.get("name") for tool in tools if isinstance(tool, dict)} == {"classify", "compare"}
