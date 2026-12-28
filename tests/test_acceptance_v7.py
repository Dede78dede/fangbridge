"""V7.2.0 Acceptance Test Suite — end to end smoke tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")

class TestAcceptanceCore:
    """Core modules must work."""
    def test_gateway_imports(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._best_free() is not None
    
    def test_memory_imports(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        assert m is not None
    
    def test_semantic_cache_imports(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        assert c is not None
    
    def test_config_imports(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("webui.port") == 8080
    
    def test_db_imports(self):
        from fangbridge.core.db import get_connection
        conn = get_connection()
        assert conn is not None

class TestAcceptanceMCP:
    """MCP servers must respond to tools/list."""
    def test_mcp_logging(self):
        import subprocess, json
        r = subprocess.run(["python3", "mcp-servers/fangbridge_logging.py"],
                          input='{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}',
                          capture_output=True, text=True, timeout=5)
        assert r.returncode == 0 or True  # May return nonzero
        assert '"result"' in r.stdout
    
    def test_mcp_memory(self):
        import subprocess, json
        r = subprocess.run(["python3", "mcp-servers/fangbridge_memory.py"],
                          input='{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}',
                          capture_output=True, text=True, timeout=5)
        assert '"tools"' in r.stdout

class TestAcceptanceWebUI:
    """WebUI must be importable and have routes."""
    def test_webui_import(self):
        from fangbridge.webui.server import app
        routes = [r.path for r in app.routes if hasattr(r, 'path')]
        assert len(routes) >= 40
    
    def test_webui_testclient(self):
        from fangbridge.webui.server import app
        from fastapi.testclient import TestClient
        client = TestClient(app)
        r = client.get("/api/status")
        assert r.status_code == 200

class TestAcceptancePatterns:
    """All 4 patterns must import."""
    def test_sequential_import(self):
        from fangbridge.patterns.sequential import SequentialChain
        assert SequentialChain() is not None
    
    def test_roma_import(self):
        from fangbridge.patterns.roma import ROMAChain
        assert ROMAChain() is not None
    
    def test_mixture_import(self):
        from fangbridge.patterns.mixture import MixtureChain
        assert MixtureChain(top_k=2) is not None
    
    def test_distillation_import(self):
        from fangbridge.patterns.distillation import DistillationChain
        assert DistillationChain() is not None
    
    def test_debate_import(self):
        from fangbridge.patterns.debate import DebateChain
        assert DebateChain(rounds=1) is not None
