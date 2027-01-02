"""E2E Pipeline Test — Chat → Gateway → Cache → Memory → Compaction."""
import sys
import os
import asyncio

sys.path.insert(0, "src")


class TestE2EPipeline:
    def test_full_chat_pipeline(self, tmp_path, monkeypatch):
        """Exercise gateway caching, memory persistence, and compaction offline."""
        from fangbridge.core import semantic_cache
        from fangbridge.core.gateway import LLMGateway
        from fangbridge.core.memory_tiers import TieredMemory
        from fangbridge.utils.compaction import ContextCompactor

        class OfflineCache:
            def __init__(self):
                self.entries = {}

            def get(self, query):
                return self.entries.get(query)

            def set(self, query, response):
                self.entries[query] = response

        cache = OfflineCache()
        monkeypatch.setattr(semantic_cache, "get_cache", lambda: cache)

        gw = LLMGateway()
        monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")
        provider_calls = []

        def offline_sync_call(provider, prompt, api_key):
            assert api_key == "offline-test-key"
            provider_calls.append((provider, prompt))
            response = {"text": "hello", "provider": provider}
            cache.set(prompt, response["text"])
            return response

        monkeypatch.setattr(gw, "_sync_call", offline_sync_call)
        prompt = f"offline e2e pipeline {tmp_path.name}"
        gateway_result = asyncio.run(gw.call(prompt, provider="gemini"))
        assert gateway_result == {"text": "hello", "provider": "gemini"}

        cached_result = asyncio.run(gw.call(prompt, provider="gemini"))
        assert cached_result == {"text": "hello", "cached": True, "provider": "cache"}
        assert provider_calls == [("gemini", prompt)]
        assert cache.entries == {prompt: "hello"}

        # Persist the actual gateway result in an explicitly temporary SQLite DB.
        memory = TieredMemory(str(tmp_path / "tiered_memory.sqlite"))
        try:
            memory.store_l0(prompt, agent="user")
            memory.store_l0(gateway_result["text"], agent="assistant")
            stored = memory.get_l0(limit=2)
            assert {(row["content"], row["agent"]) for row in stored} == {
                (prompt, "user"),
                (gateway_result["text"], "assistant"),
            }
        finally:
            memory.conn.close()

        # Summarization is deterministic so this test cannot reach a provider.
        compactor = ContextCompactor(keep_last=3)
        messages = [
            {"role": "user", "content": f"history item {index}"}
            for index in range(15)
        ]
        messages[-1] = {"role": "assistant", "content": gateway_result["text"]}

        def summarize_older(older):
            assert len(older) == 12
            assert older[0]["content"] == "history item 0"
            assert older[-1]["content"] == "history item 11"
            return "offline summary"

        monkeypatch.setattr(compactor, "_summarize", summarize_older)
        compacted = compactor.compact(messages)
        assert compacted == [
            {"role": "system", "content": "[Previous context summary]: offline summary"},
            *messages[-3:],
        ]
        expected_tokens_saved = sum(
            len(message["content"].split()) for message in messages[:-3]
        ) - len("offline summary".split())
        assert compactor.stats() == {
            "compactions": 1,
            "tokens_saved": expected_tokens_saved,
            "keep_last": 3,
        }

    def test_export_pipeline(self, monkeypatch):
        """Export pipeline works end-to-end against the in-process test client."""
        from types import SimpleNamespace
        from fangbridge.core import memory as memory_module
        from fangbridge.core import memory_tiers, semantic_cache
        from fangbridge.utils import config_loader
        from fangbridge.webui.server import app
        from fastapi.testclient import TestClient

        monkeypatch.setattr(memory_module, "get_memory", lambda: object())
        monkeypatch.setattr(
            memory_tiers,
            "get_tiered_memory",
            lambda: SimpleNamespace(
                stats=lambda: {"entries": 0},
                get_l0=lambda limit=100: [],
                get_profile=lambda: {},
            ),
        )
        monkeypatch.setattr(
            semantic_cache, "get_cache", lambda: SimpleNamespace(stats=lambda: {"size": 0})
        )
        monkeypatch.setattr(
            config_loader, "cfg", SimpleNamespace(all=lambda: {"offline_fixture": True})
        )
        client = TestClient(app)
        memory_response = client.get("/api/export/memory")
        assert memory_response.status_code == 200
        memory_export = memory_response.json()
        assert set(memory_export) == {
            "tiers_stats", "l0_entries", "l3_profile", "cache_stats",
            "classic_memory", "exported_at",
        }
        assert memory_export["tiers_stats"] == {"entries": 0}
        assert memory_export["l0_entries"] == []
        assert memory_export["l3_profile"] == {}
        assert memory_export["cache_stats"] == {"size": 0}
        assert memory_export["classic_memory"] == "object"
        assert isinstance(memory_export["exported_at"], str) and memory_export["exported_at"]
        config_response = client.get("/api/export/config")
        assert config_response.status_code == 200
        assert config_response.json() == {"offline_fixture": True}


class TestSecurity:
    def test_no_secrets_in_config_export(self, monkeypatch):
        """Config export does not expose synthetic provider credentials."""
        synthetic = {
            "GEMINI_API_KEY": "synthetic-gemini-credential-never-export",
            "DEEPSEEK_API_KEY": "synthetic-deepseek-credential-never-export",
            "NVIDIA_API_KEY": "synthetic-nvidia-credential-never-export",
            "OPENAI_API_KEY": "synthetic-openai-credential-never-export",
            "JULES_API_KEY": "synthetic-jules-credential-never-export",
            "ANTHROPIC_API_KEY": "synthetic-anthropic-credential-never-export",
        }
        for name, value in synthetic.items():
            monkeypatch.setenv(name, value)

        from fangbridge.webui.server import app
        from fastapi.testclient import TestClient

        response = TestClient(app).get("/api/export/config")
        assert response.status_code == 200
        for credential in synthetic.values():
            assert credential not in response.text
        data = response.json()
        for key, value in data.items():
            if "api_key" in key.lower() or "key" in key.lower():
                assert value in (None, "", "***", "[REDACTED]")

    def test_no_sql_injection_in_search(self, tmp_path):
        """Memory search should not crash on SQL injection attempts."""
        from fangbridge.core.memory import MemoryStore

        memory = MemoryStore(str(tmp_path / "memory.sqlite"))
        try:
            injections = [
                "'; DROP TABLE memories; --",
                "' OR 1=1 --",
                "1' UNION SELECT * --",
                "x'; SELECT 1; --",
            ]
            for injection in injections:
                results = asyncio.run(memory.search(injection))
                assert isinstance(results, list)
        finally:
            memory.close()

    def test_no_xss_in_webui_search(self, monkeypatch):
        """The no-results HTML escapes the user-controlled search query."""
        from types import SimpleNamespace
        from fangbridge.core import engram as engram_module
        from fangbridge.core import memory_tiers, wikillm
        from fangbridge.webui.server import app
        from fastapi.testclient import TestClient

        monkeypatch.setattr(
            memory_tiers,
            "get_tiered_memory",
            lambda: SimpleNamespace(search_l1=lambda query, limit=3: []),
        )
        monkeypatch.setattr(
            engram_module, "Engram", lambda: SimpleNamespace(available=False)
        )
        monkeypatch.setattr(
            wikillm, "WikiLLM", lambda: SimpleNamespace(search=lambda query: [])
        )
        xss = '<script>alert("xss")</script>'
        response = TestClient(app).get(
            "/api/unified/search", params={"q": xss}
        )
        assert response.status_code == 200
        assert "<script>" not in response.text.lower()
        assert "&lt;script&gt;" in response.text.lower()

    def test_no_xss_in_webui_search_result_content(self, monkeypatch):
        """Search result content is rendered as text, not executable markup."""
        from types import SimpleNamespace
        from fangbridge.core import engram as engram_module
        from fangbridge.core import memory_tiers, wikillm
        from fangbridge.webui.server import app
        from fastapi.testclient import TestClient

        payload = '<script>alert("result")</script>'
        monkeypatch.setattr(
            memory_tiers,
            "get_tiered_memory",
            lambda: SimpleNamespace(
                search_l1=lambda query, limit=3: [{"fact": payload}]
            ),
        )
        monkeypatch.setattr(
            engram_module, "Engram", lambda: SimpleNamespace(available=False)
        )
        monkeypatch.setattr(
            wikillm, "WikiLLM", lambda: SimpleNamespace(search=lambda query: [])
        )
        response = TestClient(app).get(
            "/api/unified/search", params={"q": "needle"}
        )
        assert response.status_code == 200
        assert "<script>" not in response.text.lower()
        assert "&lt;script&gt;" in response.text.lower()
