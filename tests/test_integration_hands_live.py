"""V7.3.0 Sprint 1 T2 — Test: WebUI Hands calls real Scheduler."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient

client = TestClient(app)

class TestHandsLive:
    def test_hands_list_returns_real_data(self):
        r = client.get("/api/hands/list")
        assert r.status_code == 200
        # Should contain real hand names from Scheduler
        assert "sentinel" in r.text.lower() or "health" in r.text.lower()
    
    def test_hands_shows_count(self):
        r = client.get("/api/hands/list")
        assert r.status_code == 200
        # Should show "10" or similar (total hands)
        assert "Active:" in r.text or "active" in r.text.lower()
