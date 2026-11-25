"""FangBridge Multi-Agent Debate Pattern — Proponent vs Opponent → Moderator.

Three-agent debate architecture:
  1. Proponent: argues FOR the proposal
  2. Opponent: argues AGAINST, finds weaknesses
  3. Moderator: synthesizes final answer from both sides

Uses LLM Gateway for all three agents. Improves answer quality
by forcing adversarial review before final output.
"""
from __future__ import annotations
import asyncio, json, time
from typing import Any


class DebateAgent:
    """Single agent in a debate with a specific role."""

    def __init__(self, role: str, system_prompt: str) -> None:
        self.role = role
        self.system_prompt = system_prompt
        self.arguments: list[str] = []

    async def argue(self, topic: str, opponent_args: list[str] | None = None) -> str:
        """Generate an argument on the topic."""
        from fangbridge.core.gateway import LLMGateway

        context = f"Topic: {topic}\n"
        if opponent_args:
            context += "Opponent's arguments:\n" + "\n".join(f"- {a}" for a in opponent_args)
            context += "\n\nRespond to these points and strengthen your position."

        prompt = f"{self.system_prompt}\n\n{context}"
        gw = LLMGateway()
        result = await gw.call(prompt, provider="auto")

        if result and "text" in result:
            self.arguments.append(result["text"])
            return result["text"]
        return f"[{self.role}]: No response generated"


class DebateChain:
    """Three-agent debate: Proponent → Opponent → Moderator."""

    def __init__(self, rounds: int = 2) -> None:
        self.rounds = rounds
        self.proponent = DebateAgent(
            "Proponent",
            "You are the PRO side. Argue passionately for the proposal. Be concise."
        )
        self.opponent = DebateAgent(
            "Opponent",
            "You are the CON side. Find flaws, risks, and counter-arguments. Be concise."
        )
        self.moderator = DebateAgent(
            "Moderator",
            "You are a neutral moderator. Synthesize both sides and give a balanced final verdict with reasoning."
        )

    async def run(self, topic: str) -> dict[str, Any]:
        """Run the full debate and return the verdict."""
        start_ts = time.time()
        history: list[dict[str, str]] = []

        # Round 1: Proponent → Opponent
        for r in range(self.rounds):
            pro_arg = await self.proponent.argue(
                topic,
                self.opponent.arguments if r > 0 else None
            )
            history.append({"round": str(r + 1), "agent": "proponent", "argument": pro_arg[:500]})

            opp_arg = await self.opponent.argue(
                topic,
                self.proponent.arguments
            )
            history.append({"round": str(r + 1), "agent": "opponent", "argument": opp_arg[:500]})

        # Final: Moderator synthesizes
        all_args = "\n".join(
            f"[{h['agent']} R{h['round']}]: {h['argument'][:300]}"
            for h in history
        )
        verdict = await self.moderator.argue(
            f"Synthesize this debate on: {topic}\n\nArguments:\n{all_args}"
        )

        return {
            "topic": topic,
            "rounds": self.rounds,
            "history": history,
            "verdict": verdict,
            "elapsed_ms": int((time.time() - start_ts) * 1000),
        }
