"""Fase159: OpenRouter fascia50 e data_collection deny nel free-pool."""
from pathlib import Path

from fangbridge.free_pool import load_config
from fangbridge.free_pool.pool import FreePool
from fangbridge.free_pool.types import DataClass, Provider, Quota


def test_openrouter_config_deny_e_quota50():
    cfg = load_config(Path(__file__).resolve().parents[1] / "config/free-pool.toml")
    p = cfg.providers["openrouter-free"]
    assert p.data_collection == "deny"
    assert p.max_data_class is DataClass.PUBLIC
    assert p.quota.rpd == 50 and p.quota.rpm == 20
    assert p.quota.verified_on == "2026-12-26"


def test_http_body_include_provider_deny(monkeypatch):
    seen = {}
    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"choices":[{"message":{"content":"ok"}}]}'
    def fake_urlopen(req, timeout):
        import json
        seen.update(json.loads(req.data)); return Resp()
    monkeypatch.setattr("fangbridge.free_pool.pool.urllib.request.urlopen", fake_urlopen)
    p = Provider(name="openrouter-free", model="openrouter/free",
                 base_url="https://openrouter.ai/api/v1", api_key_env=None,
                 free=True, max_data_class=DataClass.PUBLIC,
                 quota=Quota(rpd=50, verified_on="2026-12-26"),
                 data_collection="deny")
    status, _ = FreePool._http(p, ({"role": "user", "content": "hi"},), 8, 5)
    assert status == 200
    assert seen["provider"] == {"data_collection": "deny"}
