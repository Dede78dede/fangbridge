"""Error handling tests across modules."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

class TestErrorHandling:
    def test_autonomy_plan_no_gateway(self):
        """Planner handles missing gateway gracefully."""
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        result = asyncio.run(aut.plan("test"))
        assert "goal" in result
    
    def test_code_intel_missing_file(self):
        """CodeIntel handles missing files."""
        from fangbridge.agents.code_intel import CodeIntel
        ci = CodeIntel()
        result = asyncio.run(ci.review("/nonexistent/path.py"))
        assert "error" in result
    
    def test_scheduler_unknown_hand(self):
        """Scheduler handles unknown hand names."""
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        result = asyncio.run(s.run_hand("this_hand_does_not_exist"))
        assert "error" in result
    
    def test_router_empty_query(self):
        """Router handles empty query."""
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        result = asyncio.run(r.classify(""))
        assert result["domain"] in ["general"]
    
    def test_session_list_empty(self):
        """Session list on empty DB returns empty list."""
        from fangbridge.core.session import SessionStore
        s = SessionStore(":memory:")
        results = asyncio.run(s.list_sessions())
        assert results == []
