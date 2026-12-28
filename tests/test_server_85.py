import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient

client = TestClient(app)

class TestServer85:
    def test_dashboard_api(self):
        r = client.get("/api/status")
        assert r.status_code == 200
    
    def test_memory_stats_api(self):
        r = client.get("/api/memory/stats")
        assert r.status_code == 200
    
    def test_gateway_api(self):
        r = client.get("/api/gateway")
        assert r.status_code == 200
    
    def test_providers_api(self):
        r = client.get("/api/providers")
        assert r.status_code == 200
    
    def test_hands_list_api(self):
        r = client.get("/api/hands/list")
        assert r.status_code == 200
    
    def test_mcp_list_api(self):
        r = client.get("/api/mcp/list")
        assert r.status_code == 200
    
    def test_engram_search_empty(self):
        r = client.get("/api/engram/search?q=")
        assert r.status_code == 200
    
    def test_wiki_search_empty(self):
        r = client.get("/api/wiki/search?q=")
        assert r.status_code == 200
    
    def test_router_classify(self):
        r = client.get("/api/router/classify?q=test")
        assert r.status_code == 200
    
    def test_defense_status(self):
        r = client.get("/api/defense/status")
        assert r.status_code == 200
    
    def test_sync_status(self):
        r = client.get("/api/sync")
        assert r.status_code == 200
    
    def test_work_status(self):
        r = client.get("/api/work/status")
        assert r.status_code == 200
    
    def test_bridge_status(self):
        r = client.get("/api/bridge/status")
        assert r.status_code == 200
    
    def test_system_health(self):
        r = client.get("/api/system/health")
        assert r.status_code == 200
    
    def test_logs_api(self):
        r = client.get("/api/logs")
        assert r.status_code == 200
