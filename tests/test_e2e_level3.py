"""E2E Level 3: Full System — Orchestrator → Sequential → Gateway → Memory → Engram."""
import sys, os, json, subprocess, asyncio, pytest
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
DEEPSEEK = os.path.expanduser("~/.deepseek")

def call_mcp(server_path: str, tool: str, args: dict = None, timeout: int = 60) -> dict:
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": tool, "arguments": args or {}}
    }) + "\n"
    r = subprocess.run(["python3", server_path], input=req,
                      capture_output=True, text=True, timeout=timeout)
    if '"result"' in r.stdout:
        data = json.loads(r.stdout)
        content = data["result"]["content"][0]["text"]
        try:
            return json.loads(content)
        except:
            return {"raw": content}
    return {"error": r.stderr[:200]}

class TestE2ELevel3:
    def test_orchestrator_health(self):
        """Step 1: Orchestrator reports system health."""
        result = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_orchestrator_manager.py",
            "orch_health"
        )
        assert "error" not in result, f"Orchestrator failed: {result}"
        assert "pool_size" in result or "ram_mb" in result
    
    def test_cli_detect_tools(self):
        """Step 2: CLI detects available AI tools."""
        result = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_cli_orchestrator.py",
            "cli_detect"
        )
        assert "error" not in result
    
    def test_memory_store_and_engram_sync(self):
        """Step 3-4: Store memory → sync to engram."""
        # Store via memory MCP
        mem_result = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_memory.py",
            "memory_store",
            {"content": "E2E full system test observation"}
        )
        assert "error" not in mem_result
        
        # Sync engram
        engram_engram_result = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_engram_bridge.py",
            "engram_sync", timeout=240  # full sync is slow (Fase 30)
        )
        assert "error" not in engram_engram_result
    
    def test_mcp_roundtrip_5_servers(self):
        """Step 5: MCP roundtrip on 5 critical servers."""
        servers = [
            ("fangbridge_memory.py", "memory_stats"),
            ("fangbridge_router_thin.py", "classify"),
            ("fangbridge_wikillm.py", "wiki_search"),
            ("fangbridge_unified_search.py", "unified_search"),
            ("fangbridge_sequential.py", "sequential_run"),
        ]
        for server, tool in servers:
            args = {"query": "test"} if "search" in tool or "classify" in tool or "run" in tool else {}
            result = call_mcp(f"{DEEPSEEK}/mcp-servers/{server}", tool, args)
            assert "error" not in result, f"{server}/{tool} failed: {result}"
    
    def test_full_workflow_coherence(self):
        """Verify orchestrator → gateway → memory coherence."""
        # Get orchestrator health
        health = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_orchestrator_manager.py",
            "orch_health"
        )
        # Get gateway status
        gateway = call_mcp(
            f"{DEEPSEEK}/mcp-servers/llm_gateway.py",
            "llm_gateway_status"
        )
        # Get memory stats
        memory = call_mcp(
            f"{DEEPSEEK}/mcp-servers/fangbridge_memory.py",
            "memory_stats"
        )
        # All should return valid data
        assert "error" not in health
        assert "error" not in gateway
        assert "error" not in memory
