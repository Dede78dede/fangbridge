import sys, os, asyncio, pytest
sys.path.insert(0, "src")

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestBridge85:
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_solve_both_modes(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        # Without ROMA
        r1 = asyncio.run(b.solve("test", use_roma=False))
        assert isinstance(r1, dict)
    
    def test_bridge_status_components(self, monkeypatch):
        import json
        from io import BytesIO
        from fangbridge.core.bridge import IntegrationBridge

        requests = []
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"name": "lookup"}, {"name": "search"}]},
        }

        def synthetic_urlopen(request, timeout):
            requests.append((request, timeout))
            return BytesIO(json.dumps(payload).encode("utf-8"))

        monkeypatch.setattr("urllib.request.urlopen", synthetic_urlopen)
        b = IntegrationBridge()
        s = b.status()  # the loopback response is synthetic; no socket is used
        assert "components" in s
        assert len(requests) == 1
        request, timeout = requests[0]
        assert request.full_url == "http://127.0.0.1:50051/mcp"
        assert json.loads(request.data) == {
            "jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}
        }
        assert timeout == 5
        assert s["components"]["openfang"] == {
            "available": True, "tools": 2, "tool_list": ["lookup", "search"]
        }
    
    def test_bridge_history_type(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert isinstance(b.history, list)
