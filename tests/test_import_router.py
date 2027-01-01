"""Import-based tests for Semantic Router."""
import sys
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp-servers"))  # Fase148 hermetic


def _isolated_subprocess_env(home):
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


class TestRouter:
    def test_router_tools_list(self, tmp_path):
        """Router exposes classify and compare tools."""
        import subprocess

        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=5,
            cwd=ROOT,
            env=_isolated_subprocess_env(tmp_path),
        )
        assert result.returncode == 0, result.stderr
        response = json.loads(result.stdout.strip())
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == 1
        assert "result" in response and "error" not in response
        tools = [tool["name"] for tool in response["result"]["tools"]]
        assert tools == ["classify", "compare"]

    def test_router_classify_code(self, tmp_path):
        """Classify returns a valid deterministic domain and all score fields."""
        import subprocess

        req = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "classify", "arguments": {"query": "how to fix python bug"}},
        })
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=5,
            cwd=ROOT,
            env=_isolated_subprocess_env(tmp_path),
        )
        assert result.returncode == 0, result.stderr
        response = json.loads(result.stdout.strip())
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == 1
        assert "result" in response and "error" not in response
        result_body = response["result"]
        assert isinstance(result_body, dict) and result_body.get("isError") is not True
        content = result_body.get("content")
        assert isinstance(content, list) and len(content) == 1
        data = json.loads(content[0]["text"])
        assert data["domain"] in {"code", "reasoning", "factual", "creative", "fast", "general"}
        assert set(data["scores"]) == {"code", "reasoning", "factual", "creative", "fast", "general"}

    def test_router_compare(self, tmp_path):
        """Compare returns scores for the requested domains."""
        import subprocess

        req = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "compare",
                "arguments": {"query": "python", "domains": "code,reasoning"},
            },
        })
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "mcp-servers", "fangbridge_semantic_router.py")],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=5,
            cwd=ROOT,
            env=_isolated_subprocess_env(tmp_path),
        )
        assert result.returncode == 0, result.stderr
        response = json.loads(result.stdout.strip())
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == 1
        assert "result" in response and "error" not in response
        result_body = response["result"]
        assert isinstance(result_body, dict) and result_body.get("isError") is not True
        content = result_body.get("content")
        assert isinstance(content, list) and len(content) == 1
        data = json.loads(content[0]["text"])
        assert set(data["domains"]) == {"code", "reasoning"}
        assert all(0.0 <= score <= 1.0 for score in data["domains"].values())
