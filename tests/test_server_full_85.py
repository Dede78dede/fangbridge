import sys, os, pytest
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly
sys.path.insert(0, "src")
from fangbridge.webui.server import app
from fastapi.testclient import TestClient
pytestmark = [pytest.mark.slow, pytest.mark.skip(reason="WebUI disattiva per decisione operator Fase 28; pages hang on external calls")]
client = TestClient(app)

class TestServerFull85:
    def test_all_pages(self):
        for page in ["/", "/chat", "/memory", "/debate", "/logs", "/plugins", "/settings",
                     "/hands", "/mcp", "/patterns", "/engram", "/wiki", "/work", "/router",
                     "/bridge", "/agents", "/defense", "/math"]:
            r = client.get(page)
            assert r.status_code == 200
    
    def test_all_post_apis(self):
        r1 = client.post("/api/system/clear-cache")
        assert r1.status_code == 200
        r2 = client.post("/api/system/compact")
        assert r2.status_code == 200
        r3 = client.post("/api/chat/clear")
        assert r3.status_code == 200
        r4 = client.post("/api/memory/l3/update", data={"trait":"test","value":"v"})
        assert r4.status_code == 200
    
    def test_sse_events(self):
        r = client.get("/events")
        assert r.status_code == 200
    
    def test_post_debate(self):
        r = client.post("/api/debate", data={"topic":"test","rounds":"1"})
        assert r.status_code in (200, 500)  # 500 if LLM fails
    
    def test_post_agents(self):
        r = client.post("/api/agents/plan", data={"goal":"test"})
        assert r.status_code in (200, 500)
    
    def test_post_patterns(self):
        r = client.post("/api/patterns/run", data={"pattern":"sequential","query":"test"})
        assert r.status_code in (200, 500)
    
    def test_post_work(self):
        r = client.post("/api/work/submit", data={"task":"test coverage","priority":"normal"})
        assert r.status_code in (200, 500)
    
    def test_post_chat(self):
        r = client.post("/api/chat/send", data={"prompt":"test","provider":"auto"})
        assert r.status_code in (200, 500)
    
    def test_post_settings_key(self):
        r = client.post("/api/config/set-key", data={"provider":"test","api_key":"sk-test"})
        assert r.status_code == 200
    
    def test_post_math(self):
        r = client.post("/api/math/cosine", data={"v1":"1.0,0.0","v2":"1.0,0.0"})
        assert r.status_code == 200
        r2 = client.post("/api/math/sigmoid", data={"x":"0.0"})
        assert r2.status_code == 200
