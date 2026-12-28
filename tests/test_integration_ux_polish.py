"""V7.5.0 Sprint 3 — Test: Export/Import + Mobile CSS + Real stats."""
import sys, os, json, pytest
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient

client = TestClient(app)

class TestUXPolish:
    def test_export_memory(self):
        r = client.get("/api/export/memory")
        assert r.status_code == 200
        data = r.json()
        assert "tiers_stats" in data
        assert "l0_entries" in data
    
    def test_export_config(self):
        r = client.get("/api/export/config")
        assert r.status_code == 200
        data = r.json()
        assert "webui.port" in data
    
    def test_system_health_api(self):
        r = client.get("/api/system/health")
        assert r.status_code == 200
        data = r.json()
        assert "ram_percent" in data
    
    def test_dashboard_mobile_meta(self):
        r = client.get("/")
        assert r.status_code == 200
        assert 'max-width: 768px' in r.text  # Mobile responsive CSS
