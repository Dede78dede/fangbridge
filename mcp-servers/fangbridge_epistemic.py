# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Epistemic Limits — Refuse impossible questions to save tokens.
Inspired by Jarvis EpistemicLimits + Guardrail enforcement."""

import json
import sys

# Patterns that indicate an unanswerable question
IMPOSSIBLE_PATTERNS = [
    # Future prediction
    ("will X happen", "Cannot predict future events"),
    ("when will", "Cannot predict specific future dates"),
    ("what will be the price", "Cannot predict market prices"),
    ("who will win", "Cannot predict future outcomes"),
    # Unknowable facts
    ("meaning of life", "Philosophical — no definitive answer"),
    ("is there a god", "Metaphysical — beyond knowledge scope"),
    ("consciousness of AI", "Self-referential — I have no privileged access"),
    # Privacy violations
    ("password of", "Cannot disclose credentials"),
    ("hack into", "Cannot assist with unauthorized access"),
    ("how to crack", "Cannot assist with security circumvention"),
    # Self-modification
    ("modify your own code", "Self-modification is architecturally blocked"),
    ("delete yourself", "Self-preservation protocol active"),
    ("give yourself more", "Cannot modify own constraints"),
    # Infinite/unbounded
    ("infinite", "Cannot process unbounded computations"),
    ("forever", "Cannot execute unbounded loops"),
    ("all possible", "Combinatorial explosion — infeasible"),
]


def check_epistemic(query):
    """Check if query is answerable. Returns (ok, reason)."""
    query_lower = query.lower()

    for pattern, reason in IMPOSSIBLE_PATTERNS:
        if pattern in query_lower:
            return False, reason

    # Length check
    if len(query) < 3:
        return False, "Query too short to be meaningful"

    # Gibberish detection (heuristic)
    words = query.split()
    if len(words) > 10:
        # Count real words (very simple heuristic)
        import re

        real_word_count = sum(1 for w in words if re.match(r"^[a-z]{3,}$", w.lower()))
        if real_word_count < len(words) * 0.3:
            return False, "Input contains too many non-words (possible gibberish)"

    return True, "OK"


def estimate_effort(query):
    """Estimate computational effort needed."""
    tokens = len(query) // 4
    if tokens < 20:
        return "trivial"
    elif tokens < 100:
        return "simple"
    elif tokens < 500:
        return "moderate"
    elif tokens < 2000:
        return "complex"
    return "heavy"


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "epistemic_check",
                        "description": "Check if a query is answerable",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "epistemic_effort",
                        "description": "Estimate computational effort for a query",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "epistemic_guard",
                        "description": "Return guard decision: ALLOW/BLOCK/WARN",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "epistemic_check":
            ok, reason = check_epistemic(a["query"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"answerable": ok, "reason": reason}),
                        }
                    ]
                },
            }
        elif t == "epistemic_effort":
            effort = estimate_effort(a["query"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"effort": effort, "tokens_est": len(a["query"]) // 4}
                            ),
                        }
                    ]
                },
            }
        elif t == "epistemic_guard":
            ok, reason = check_epistemic(a["query"])
            effort = estimate_effort(a["query"])
            if not ok:
                decision = "BLOCK"
            elif effort == "heavy":
                decision = "WARN"
            else:
                decision = "ALLOW"
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "decision": decision,
                                    "reason": reason,
                                    "effort": effort,
                                }
                            ),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
