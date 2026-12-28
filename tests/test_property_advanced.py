"""Property-based tests — advanced modules (v8.0.0)."""
import sys, os, pytest, asyncio
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly
sys.path.insert(0, "src")
from hypothesis import given, strategies as st, settings, HealthCheck

class TestPropertyCompaction:
    @given(st.integers(min_value=1, max_value=50))
    def test_compaction_reduces_or_keeps(self, n_msgs):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=3)
        msgs = [{"role": "user", "content": f"msg_{i}"} for i in range(n_msgs)]
        result = c.compact(msgs)
        assert len(result) <= len(msgs) + 1  # +1 for summary

    @given(st.integers(min_value=1, max_value=10))
    def test_compaction_result_is_list(self, keep):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=keep)
        result = c.compact([])
        assert isinstance(result, list)

class TestPropertyRouter:
    @given(st.text(min_size=1, max_size=40, alphabet=st.characters(blacklist_categories=('Cs',))))
    def test_router_classify_returns_dict(self, query):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        intent = asyncio.run(r.classify(query))
        assert isinstance(intent, dict)
        assert "domain" in intent

class TestPropertyPlugin:
    @given(st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_categories=('Cs',))),
           st.integers(min_value=0, max_value=5))
    def test_plugin_register_get(self, name, n_tools):
        from fangbridge.core.plugin_manager import PluginManager
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            tools = [{"name": f"t{i}"} for i in range(n_tools)]
            pm.register(name, d, tools)
            p = pm.get(name)
            assert p is not None
            assert len(p.tools) == n_tools

class TestPropertyLogging:
    @given(st.sampled_from(["INFO", "DEBUG", "ERROR", "WARNING"]))
    def test_logging_levels_exist(self, level):
        from fangbridge.utils.logging import LEVELS
        assert level in LEVELS

class TestPropertyConfigLoader:
    @given(st.text(min_size=1, max_size=15, alphabet=st.characters(blacklist_categories=('Cs',))))
    def test_cfg_get_nonexistent(self, key):
        from fangbridge.utils.config_loader import cfg
        result = cfg.get("nonexistent." + key)
        assert result is None or isinstance(result, (str, int, float, bool))
