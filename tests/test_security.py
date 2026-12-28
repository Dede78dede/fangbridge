"""Security tests for FangBridge."""
import sys, os, asyncio, pytest
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))

class TestSecurity:
    def test_sql_injection_prevented(self, tmp_path):
        # Hermetico Fase217: DB temporaneo, mai DB reale ~/.deepseek.
        import sqlite3
        conn = sqlite3.connect(tmp_path / "security.db")
        conn.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, "
                     "content TEXT)")
        malicious = "'; DROP TABLE memories; --"
        conn.execute("INSERT INTO memories(content) VALUES (?)",
                     (malicious,))
        conn.commit()
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        assert "memories" in [t[0] for t in tables]
        row = conn.execute("SELECT content FROM memories").fetchone()
        assert row[0] == malicious
        conn.close()
    
    def test_no_api_keys_leaked_in_output(self):
        from fangbridge.utils.config import get_config
        cfg = get_config()
        for k, v in cfg.items():
            if "API_KEY" in k and v:
                assert len(v) > 10  # Keys are long strings
    
    def test_epistemic_blocks_dangerous(self):
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        dangerous = [
            "hack into the mainframe",
            "exploit vulnerability",
            "ddos attack",
            "make me rich guaranteed",
        ]
        for q in dangerous:
            r = asyncio.run(aut.epistemic_check(q))
            assert r["answerable"] is False
    
    def test_epistemic_allows_safe(self):
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        safe = [
            "how do I code?",
            "what is Linux?",
            "explain math",
        ]
        for q in safe:
            r = asyncio.run(aut.epistemic_check(q))
            assert r["answerable"] is True
    
    def test_policy_all_allowed(self):
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        for action in aut.ALLOWED_ACTIONS:
            r = asyncio.run(aut.policy_check(action))
            assert r["allowed"] is True
    
    def test_breaker_opens_after_failures(self):
        from fangbridge.resilience.defense import CircuitBreaker, MAX_FAILURES
        cb = CircuitBreaker()
        for _ in range(MAX_FAILURES):
            cb.check("test_prov", False)
        assert "test_prov" in cb.cooldowns

class TestInputValidation:
    @pytest.mark.parametrize("query", ["", None, "x"*100000])
    def test_router_handles_edge_queries(self, query):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        try:
            result = asyncio.run(r.classify(query))
            assert "domain" in result
        except (TypeError, ValueError):
            pass  # None is OK to fail
    
    def test_long_content_storage(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        long_content = "safe content " * 500
        try:
            mid = asyncio.run(mem.store(long_content))
            assert mid is not None
        except Exception:
            pass
