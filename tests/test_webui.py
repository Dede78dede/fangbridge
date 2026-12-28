"""V8.0.0: WebUI integration tests."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient

client = TestClient(app)

class TestWebUIPages:
    def test_dashboard_page(self):
        r = client.get("/")
        assert r.status_code == 200
        assert "Dashboard" in r.text
    
    def test_chat_page(self):
        r = client.get("/chat")
        assert r.status_code == 200
        assert "Ask FangBridge" in r.text
    
    def test_memory_page(self):
        r = client.get("/memory")
        assert r.status_code == 200
        assert "Memory" in r.text
    
    def test_debate_page(self):
        r = client.get("/debate")
        assert r.status_code == 200
        assert "Debate" in r.text
    
    def test_plugins_page(self):
        r = client.get("/plugins")
        assert r.status_code == 200
        assert "Plugins" in r.text
    
    def test_logs_page(self):
        r = client.get("/logs")
        assert r.status_code == 200
        assert "Logs" in r.text

class TestWebUIAPI:
    def test_api_status(self):
        r = client.get("/api/status")
        assert r.status_code == 200
    
    def test_api_memory_stats(self):
        r = client.get("/api/memory/stats")
        assert r.status_code == 200
    
    def test_api_memory_l0(self):
        r = client.get("/api/memory/l0")
        assert r.status_code == 200
    
    def test_api_memory_l1(self):
        r = client.get("/api/memory/l1")
        assert r.status_code == 200
    
    def test_api_memory_l3_update(self):
        r = client.post("/api/memory/l3/update", data={"trait": "test", "value": "pytest"})
        assert r.status_code == 200
    
    def test_api_plugins(self):
        r = client.get("/api/plugins")
        assert r.status_code == 200
    
    def test_api_sync(self):
        r = client.get("/api/sync")
        assert r.status_code == 200
        data = r.json()
        assert "mode" in data
    
    def test_api_gateway(self):
        r = client.get("/api/gateway")
        assert r.status_code == 200
        data = r.json()
        assert "best_free" in data
    
    def test_api_system_clear_cache(self):
        r = client.post("/api/system/clear-cache")
        assert r.status_code == 200
    
    def test_api_system_compact(self):
        r = client.post("/api/system/compact")
        assert r.status_code == 200
    
    def test_api_system_health(self):
        r = client.get("/api/system/health")
        assert r.status_code == 200
        data = r.json()
        assert "ram_percent" in data
    
    def test_api_chat_history(self):
        r = client.get("/api/chat/history")
        assert r.status_code == 200
    
    def test_api_chat_clear(self):
        r = client.post("/api/chat/clear")
        assert r.status_code == 200
    
    def test_api_logs(self):
        r = client.get("/api/logs")
        assert r.status_code == 200
    
    def test_api_debate_history(self):
        r = client.get("/api/debate/history")
        assert r.status_code == 200
