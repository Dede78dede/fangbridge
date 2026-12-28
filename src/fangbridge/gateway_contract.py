"""vNext R5: gateway/provider contract helpers (pure stdlib, offline).

Canonical free routing remains ``fangbridge.free_pool`` + config/free-pool.toml;
the legacy llm_gateway MCP is opt-in.  This module gives both one explicit
vocabulary: provider eligibility (free-first, disabled, anonymous),
quota reservation/commit/release, retry classification and OpenAI/SSE shapes.
No secret values are ever included in audit output.
"""
from __future__ import annotations

import ast
import json
import threading
import time
import uuid
from typing import Any

ANONYMOUS = frozenset({"pollinations", "gpt4free", "ollama_free"})
RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


def provider_eligible(name: str, cfg: dict[str, Any] | None, *,
                      allow_paid: bool = False) -> tuple[bool, str]:
    if not cfg:
        return False, "unknown_provider"
    if cfg.get("disabled"):
        return False, "disabled"
    if not allow_paid and not cfg.get("free"):
        return False, "paid_not_allowed"
    if not cfg.get("key") and name not in ANONYMOUS and not cfg.get("anonymous"):
        return False, "missing_key"
    return True, "eligible"


def retryable_status(status: int | None) -> bool:
    return status in RETRYABLE_STATUS


def retry_delay_s(status: int | None, attempt: int,
                  retry_after: str | None = None) -> float:
    """Bounded backoff; Retry-After honoured only up to 5s (no storm)."""
    if retry_after:
        try:
            return max(0.0, min(float(retry_after), 5.0))
        except ValueError:
            pass
    base = 1.0 if status == 429 else 0.5
    return min(base * (2 ** max(0, attempt)), 5.0)


class QuotaBook:
    """Reservation/commit/release over committed counters.

    ``committed`` is the caller's persistent dict (period -> provider -> n).
    Reservations are in-process: reserve before dispatch, commit on HTTP
    success or outcome-unknown, release on definite failure.  A reservation
    can be settled exactly once.
    """

    def __init__(self, committed: dict[str, dict[str, int]],
                 quotas: dict[str, tuple[int, str]]) -> None:
        self.committed = committed
        self.quotas = quotas  # provider -> (quota, period); quota<=0 = no cap
        self._lock = threading.Lock()
        self._reserved: dict[str, str] = {}

    def _reserved_count(self, provider: str) -> int:
        return sum(1 for p in self._reserved.values() if p == provider)

    def remaining(self, provider: str) -> int | None:
        quota, period = self.quotas.get(provider, (0, "daily"))
        if quota <= 0:
            return None
        with self._lock:
            used = int(self.committed.get(period, {}).get(provider, 0))
            return max(0, quota - used - self._reserved_count(provider))

    def reserve(self, provider: str) -> str | None:
        quota, period = self.quotas.get(provider, (0, "daily"))
        with self._lock:
            if quota > 0:
                used = int(self.committed.get(period, {}).get(provider, 0))
                if used + self._reserved_count(provider) >= quota:
                    return None
            token = uuid.uuid4().hex
            self._reserved[token] = provider
            return token

    def commit(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            provider = self._reserved.pop(token, None)
            if provider is None:
                return False
            for period in ("daily", "monthly", "total"):
                bucket = self.committed.setdefault(period, {})
                bucket[provider] = int(bucket.get(provider, 0)) + 1
            return True

    def release(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            return self._reserved.pop(token, None) is not None


def duplicate_dict_keys(source: str, var_name: str = "PROVIDERS") -> list[str]:
    """AST check: duplicate literal keys silently overwritten in a dict."""
    tree = ast.parse(source)
    dupes: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == var_name
                   for t in node.targets):
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        seen: set[str] = set()
        for key in node.value.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                if key.value in seen:
                    dupes.append(key.value)
                seen.add(key.value)
    return dupes


def catalog_audit(providers: dict[str, dict[str, Any]],
                  priority: list[tuple[str, str, int, str]],
                  source: str = "") -> dict[str, Any]:
    """Free-first catalog audit; names/reasons only, never key values."""
    findings: list[str] = []
    for dupe in duplicate_dict_keys(source) if source else []:
        findings.append(f"duplicate_provider_key:{dupe}")
    priority_keys = [key for _name, key, _q, _p in priority]
    for name, key, _quota, _period in priority:
        cfg = providers.get(key)
        ok, reason = provider_eligible(key, cfg, allow_paid=False)
        # Missing key is deployment state, not catalog incoherence.
        if not ok and reason != "missing_key":
            findings.append(f"priority_not_free_eligible:{name}:{reason}")
        if cfg is None:
            findings.append(f"priority_unknown:{name}")
    return {
        "schema": "fangbridge.gateway-catalog-audit/1",
        "providers": len(providers),
        "free": sum(1 for c in providers.values() if c.get("free")),
        "paid": sorted(n for n, c in providers.items() if not c.get("free")),
        "disabled": sorted(n for n, c in providers.items() if c.get("disabled")),
        "priority": priority_keys,
        "force_only": sorted(set(providers) - set(priority_keys)),
        "findings": findings,
        "ok": not findings,
        "canonical_free_pool": "config/free-pool.toml + fangbridge.free_pool",
    }


def openai_chat_response(text: str, model: str, *,
                         prompt_tokens: int = 0,
                         completion_tokens: int = 0) -> dict[str, Any]:
    return {
        "id": "chatcmpl-fangbridge",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": text},
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": int(prompt_tokens),
            "completion_tokens": int(completion_tokens),
            "total_tokens": int(prompt_tokens) + int(completion_tokens),
        },
    }


def openai_error(message: str, *, code: str = "gateway_error",
                 status: int = 502) -> dict[str, Any]:
    return {"error": {"message": str(message)[:300], "type": "fangbridge_error",
                      "code": code, "status": int(status)}}


def format_sse_event(data: dict[str, Any] | str) -> str:
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return f"data: {payload}\n\n"


def parse_sse_data_line(line: str) -> dict[str, Any] | str | None:
    """Parse one SSE line; returns '[DONE]', a dict, or None to skip."""
    line = line.strip()
    if not line or line.startswith(":"):
        return None
    if not line.startswith("data:"):
        return None
    payload = line[5:].strip()
    if payload == "[DONE]":
        return "[DONE]"
    try:
        parsed = json.loads(payload)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def sse_delta_text(obj: dict[str, Any]) -> str:
    """OpenAI delta content as string or list of parts."""
    try:
        delta = obj["choices"][0].get("delta", {})
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""
    content = delta.get("content", "") if isinstance(delta, dict) else ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(str(p.get("text", "")) for p in content
                       if isinstance(p, dict))
    return ""
