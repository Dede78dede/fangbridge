"""V7.0.0 P3: Multi-Agent Debate tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")
from fangbridge.patterns.debate import DebateChain, DebateAgent

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"


class TestDebate:
    def test_debate_agent_creation(self):
        """Debate agent initializes with role."""
        agent = DebateAgent("Test", "You are a test agent")
        assert agent.role == "Test"
        assert len(agent.arguments) == 0

    def test_debate_chain_creation(self):
        """Debate chain initializes with 3 agents."""
        chain = DebateChain(rounds=1)
        assert chain.proponent.role == "Proponent"
        assert chain.opponent.role == "Opponent"
        assert chain.moderator.role == "Moderator"

    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_debate_agent_argue_without_opponent(self):
        """Agent can argue without opponent context."""
        agent = DebateAgent("Solo", "Be brief. Reply with just OK.")
        result = asyncio.run(agent.argue("test topic"))
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    @pytest.mark.slow
    def test_debate_chain_run(self):
        """Full debate chain executes all 3 agents."""
        chain = DebateChain(rounds=1)
        result = asyncio.run(chain.run("Should Python be used for web development?"))
        assert "topic" in result
        assert "verdict" in result
        assert len(result["history"]) >= 2  # At least pro + opp
        assert result["elapsed_ms"] >= 0  # Fase240: 0ms legittimo su CI veloce
