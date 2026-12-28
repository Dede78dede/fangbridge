"""V7.4.0 Sprint 2 — Test: Unified search across memory+engram+wiki."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient

client = TestClient(app)

class TestUnifiedSearch:
    def test_unified_page_200(self):
        r = client.get("/unified")
        assert r.status_code == 200
    
    def test_unified_search_empty(self):
        r = client.get("/api/unified/search?q=")
        assert r.status_code == 200
    
    def test_unified_search_returns(self):
        r = client.get("/api/unified/search?q=test")
        assert r.status_code == 200
        assert "test" in r.text.lower() or "No results" in r.text or "memory" in r.text.lower()
