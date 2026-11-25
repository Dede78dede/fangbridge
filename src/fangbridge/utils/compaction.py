"""FangBridge Context Compaction — compress conversation history for LLM efficiency.

Reduces token usage by summarizing older messages while preserving
the most recent context. Configurable window size and compaction ratio.

Typical use:
    compactor = ContextCompactor(keep_last=3)
    compact = compactor.compact(messages)
"""
from __future__ import annotations
import time
from typing import Any


class ContextCompactor:
    """Compress conversation history to save LLM tokens."""

    def __init__(self, keep_last: int = 3, max_summary_tokens: int = 200) -> None:
        self.keep_last = keep_last
        self.max_summary_tokens = max_summary_tokens
        self._compaction_count = 0
        self._tokens_saved = 0

    def compact(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        """Compact message list: keep last N, summarize the rest.
        
        >>> c = ContextCompactor(keep_last=2)
        >>> msgs = [{"role": "user", "content": f"msg {i}"} for i in range(6)]
        >>> result = c.compact(msgs)
        >>> len(result) == 3  # 1 summary + 2 recent
        True

        Args:
            messages: List of {"role": "...", "content": "..."} dicts.

        Returns:
            Compacted message list with summary prefix.
        """
        if len(messages) <= self.keep_last + 2:
            return messages  # Not enough to compact

        # Split: last N messages kept in full, rest summarized
        recent = messages[-self.keep_last:]
        older = messages[:-self.keep_last]

        # Generate summary of older messages
        summary = self._summarize(older)

        if not summary:
            return messages  # Summary failed, return original

        # Track savings
        original_tokens = sum(len(m["content"].split()) for m in older)
        summary_tokens = len(summary.split())
        self._tokens_saved += max(0, original_tokens - summary_tokens)
        self._compaction_count += 1

        # Build compacted list: summary + recent messages
        compacted = [{"role": "system", "content": f"[Previous context summary]: {summary}"}]
        compacted.extend(recent)

        return compacted

    def _summarize(self, messages: list[dict[str, str]]) -> str:
        """Generate a concise summary of older messages."""
        if not messages:
            return ""

        # Extract key content
        lines = []
        for m in messages:
            role = m.get("role", "unknown")
            content = m.get("content", "")[:300]  # Truncate each message
            lines.append(f"[{role}]: {content}")

        full_text = "\n".join(lines)

        # Try LLM-based summary
        try:
            import asyncio
            from fangbridge.core.gateway import LLMGateway
            gw = LLMGateway()
            result = asyncio.run(gw.call(
                f"Summarize this conversation history in 2-3 sentences, keeping key facts and decisions:\n{full_text}",
                provider="auto"
            ))
            if result and "text" in result:
                return result["text"][:self.max_summary_tokens * 4]  # ~4 chars per token
        except Exception:
            pass

        # Fallback: heuristic extraction
        return self._heuristic_summary(lines)

    def _heuristic_summary(self, lines: list[str]) -> str:
        """Keyword-based summary when LLM is unavailable."""
        key_lines = []
        keywords = ["decided", "agreed", "conclusion", "result", "important",
                     "error", "fix", "bug", "test", "deploy", "merge"]

        for line in lines:
            line_lower = line.lower()
            if any(kw in line_lower for kw in keywords):
                key_lines.append(line[:200])

        if key_lines:
            return " | ".join(key_lines[:5])

        # If no keywords, return first and last message
        if len(lines) >= 2:
            return f"{lines[0][:150]} ... {lines[-1][:150]}"
        return lines[0][:300] if lines else ""

    def stats(self) -> dict[str, Any]:
        """Return compaction statistics."""
        return {
            "compactions": self._compaction_count,
            "tokens_saved": self._tokens_saved,
            "keep_last": self.keep_last,
        }


# Singleton
_compactor: ContextCompactor | None = None


def get_compactor() -> ContextCompactor:
    """Get or create the global context compactor."""
    global _compactor
    if _compactor is None:
        _compactor = ContextCompactor()
    return _compactor
