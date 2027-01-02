"""FASE G: Jules and local ONNX tests."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))
MCP_SERVERS = ROOT / "mcp-servers"


@pytest.fixture(autouse=True)
def offline_hash_model(monkeypatch, tmp_path):
    from fangbridge.utils import embedding

    monkeypatch.setattr(embedding, "MODEL_PATH", str(tmp_path / "missing-model.onnx"))
    monkeypatch.setattr(embedding, "_onnx_session", None)
    monkeypatch.setattr(embedding, "_onnx_loaded", False)


class TestONNXModel:
    def test_hash_fallback_is_used_without_onnx_model(self):
        """A missing temporary model selects the deterministic local hash fallback."""
        import fangbridge.utils.embedding as embedding

        embedding._ensure_onnx()
        assert embedding._onnx_session is None
        vector = embedding.embed("offline embedding check")
        assert len(vector) == 384
        assert vector == embedding._hash_embed("offline embedding check")

    def test_batch_embed_returns_deterministic_vectors(self):
        from fangbridge.utils.embedding import batch_embed, embed

        texts = ["hello", "world", "test", "python", "code"]
        vectors = batch_embed(texts)
        assert len(vectors) == len(texts)
        assert all(len(vector) == 384 for vector in vectors)
        assert vectors == [embed(text) for text in texts]

    def test_embedding_cache_persist(self):
        from fangbridge.utils.embedding import cosine_sim, embed

        first = embed("cache test A")
        second = embed("cache test A")
        assert cosine_sim(first, second) > 0.999


class TestJulesIntegration:
    @staticmethod
    def _payload(response):
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == 1
        assert "error" not in response
        assert "result" in response
        return json.loads(response["result"]["content"][0]["text"])

    def test_jules_submit_without_key_returns_explicit_offline_error(self, monkeypatch):
        import fangbridge_writer as writer

        monkeypatch.setattr(writer, "JULES_KEY", "")
        response = writer.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "code_jules_submit",
                "arguments": {"task": "synthetic offline test", "repo": "public-fixture"},
            },
        })
        payload = self._payload(response)
        assert payload["error"] == "JULES_API_KEY not configured"

    def test_code_generate_uses_stubbed_gateway(self, monkeypatch):
        import fangbridge_writer as writer

        calls = []

        def offline_gateway(prompt, provider=None):
            calls.append(provider)
            return {"text": "def sort_items(items):\n    return sorted(items)", "provider": provider}

        monkeypatch.setattr(writer, "_gateway", offline_gateway)
        response = writer.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "code_generate",
                "arguments": {
                    "description": "sort a list",
                    "language": "python",
                    "provider": "auto",
                },
            },
        })
        payload = self._payload(response)
        assert payload["code"] == "def sort_items(items):\n    return sorted(items)"
        assert payload["provider"] == "deepseek"
        assert calls == ["deepseek"]
