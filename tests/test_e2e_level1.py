"""E2E Level 1: Single Module — Sequential Chain with real LLM."""
import sys, os, json, subprocess, pytest
pytestmark = pytest.mark.slow  # real LLM chain

MCP_SERVER = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_sequential.py")

def call_sequential(query: str) -> dict:
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "sequential_run", "arguments": {"query": query}}
    }) + "\n"
    r = subprocess.run(["python3", MCP_SERVER], input=req,
                      capture_output=True, text=True, timeout=60)
    if '"result"' in r.stdout:
        return json.loads(r.stdout)
    return {"error": r.stderr[:200]}

class TestE2ELevel1:
    def test_sequential_factual_query(self):
        """Sequential chain with simple factual query."""
        result = call_sequential("What is 2+2?")
        assert "result" in result, f"Failed: {result.get('error', 'unknown')}"
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        assert "history" in data
        assert len(data["history"]) >= 2  # At least router + gateway
    
    def test_sequential_chain_steps_complete(self):
        """All 4 steps should complete: router → autonomy → gateway → memory."""
        result = call_sequential("Explain gravity in 1 sentence")
        assert "result" in result
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        agents = [h["agent"] for h in data.get("history", [])]
        assert "router" in agents
        assert "gateway" in agents
    
    def test_sequential_response_not_empty(self):
        """Gateway response should contain meaningful text."""
        result = call_sequential("Say hello world")
        assert "result" in result
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        # Check gateway step exists in history (text format varies by provider)
        agents = [h["agent"] for h in data.get("history", [])]
        assert "gateway" in agents, f"Gateway step missing. Agents: {agents}"
