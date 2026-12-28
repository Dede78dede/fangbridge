"""E2E Level 2: Multi-Module — Memory Workflow + Gateway Routing."""
import sys, os, json, subprocess, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestE2ELevel2:
    def test_memory_store_search_workflow(self):
        """Store → search → verify memory workflow."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        
        # Store test memories
        texts = [f"e2e test memory {i}: important data point {i}" for i in range(5)]
        for t in texts:
            asyncio.run(mem.store(t))
        
        # Search should find them
        results = asyncio.run(mem.search("e2e test memory", top_k=5))
        assert len(results) >= 1, "No results found"
        assert any("e2e" in r.get("content", "") for r in results)
    
    def test_gateway_free_status(self):
        """Gateway reports free providers."""
        req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "llm_gateway_free_status", "arguments": {}}
        }) + "\n"
        gateway = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")
        r = subprocess.run(["python3", gateway], input=req,
                          capture_output=True, text=True, timeout=30)
        assert '"result"' in r.stdout, f"Gateway failed: {r.stderr[:200]}"
        data = json.loads(r.stdout)
        content = data["result"]["content"][0]["text"]
        status = json.loads(content)
        assert "gemini" in str(status).lower() or "free" in str(status).lower()
    
    def test_gateway_call_gemini(self):
        """Call Gemini via gateway."""
        req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "llm_gateway_call", "arguments": {"prompt": "Say OK", "provider": "gemini"}}
        }) + "\n"
        gateway = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")
        r = subprocess.run(["python3", gateway], input=req,
                          capture_output=True, text=True, timeout=60)
        assert '"result"' in r.stdout, f"Gemini call failed: {r.stderr[:200]}"
        data = json.loads(r.stdout)
        content = data["result"]["content"][0]["text"]
        result = json.loads(content)
        assert "text" in result
        assert "text" in result  # Gateway responded
