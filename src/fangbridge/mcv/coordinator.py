"""MCV Coordinator — 4-level degradation architecture.

Level 0: Direct     (1 call,  fastest, baseline quality)
Level 1: Self-Crit  (2 calls, self-review)
Level 2: Debate     (3 agents, 2 rounds = 7 calls)
Level 3: MCV Full   (3 agents + verifier + consensus = 12 calls)

Auto-degrades when providers timeout.
"""
import json
import os
from typing import Any
import subprocess
import time

GATEWAY = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")

PROVIDERS = {
    "proponent": "nvidia",      # DeepSeek V4 Flash — balanced, creative
    "opponent":  "mistral",     # Codestral — analytical, critical
    "moderator": "gemini",      # Gemini Flash — synthesizing
    "verifier":  "cerebras",    # Llama 3.3 70B — cross-check
    "consensus": "cloudflare",  # Llama 3.2 3B — lightweight voting
    "fallback":  "pollinations",# Anonymous, unlimited
}

def _call(prompt: str, provider: str = "pollinations", timeout: int = 20) -> dict[str, Any]:
    """Call LLM Gateway. Returns {'text': str, 'provider': str} or {'error': str}."""
    params = {"name": "llm_gateway_call", "arguments": {"prompt": prompt, "provider": provider}}
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
    try:
        r = subprocess.run(["python3", GATEWAY], input=json.dumps(payload)+"\n",
                          capture_output=True, text=True, timeout=timeout)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    data = json.loads(text) if isinstance(text, str) else text
                    if isinstance(data, dict):
                        # Gateway wraps responses: {"text": "{\"answer\":\"Paris\"}", ...}
                        inner = data.get("text", "")
                        # Try parsing inner as JSON (nested gateway format)
                        if isinstance(inner, str) and inner.startswith("{"):
                            try:
                                nested = json.loads(inner)
                                if isinstance(nested, dict):
                                    actual_text = nested.get("answer", nested.get("text", str(nested)))
                                    return {"text": actual_text, "provider": data.get("routed_via", data.get("model", provider))}
                            except Exception: pass
                        return {"text": inner, "provider": data.get("routed_via", data.get("model", provider)), "method": "direct"}
            except Exception: pass
    except subprocess.TimeoutExpired:
        return {"error": f"Timeout ({timeout}s)", "provider": provider, "method": "failed"}
    except Exception as e:
        return {"error": str(e)[:200], "provider": provider, "method": "failed"}
    return {"error": "No response", "provider": provider, "method": "failed"}

def level_0_direct(prompt: str) -> dict[str, Any]:
    """Single call via gateway. Baseline."""
    return _call(prompt, "pollinations", 20)

def level_1_self_critique(prompt: str) -> dict[str, Any]:
    """Generate answer → self-review → improve."""
    first = _call(prompt, PROVIDERS["proponent"], 20)
    if "error" in first:
        return level_0_direct(prompt)

    review_prompt = f"Review this answer critically. Identify 1-2 weaknesses and suggest improvements:\n\nAnswer: {first['text'][:1000]}\n\nReturn ONLY the improved answer."
    improved = _call(review_prompt, PROVIDERS["moderator"], 20)

    if "error" in improved:
        return first

    return {
        "text": improved.get("text", first["text"]),
        "method": "self-critique",
        "original_provider": first.get("provider"),
        "reviewer_provider": improved.get("provider")
    }

def level_2_debate(prompt: str, rounds: int = 2) -> dict[str, Any]:
    """Proponent vs Opponent → Moderator synthesis."""
    # Round 1: both argue
    pro = _call(f"Argue FOR this position concisely (max 200 words):\n{prompt}", PROVIDERS["proponent"], 20)
    if "error" in pro: return level_1_self_critique(prompt)

    con = _call(f"Argue AGAINST this position. Find flaws, risks, counter-arguments (max 200 words):\n{prompt}", PROVIDERS["opponent"], 20)
    if "error" in con: return level_1_self_critique(prompt)

    # Round 2: each responds to the other
    pro2 = _call(f"Your opponent argued:\n{con['text'][:500]}\n\nDefend your position. Counter their points concisely (max 150 words).", PROVIDERS["proponent"], 20)
    con2 = _call(f"Your opponent argued:\n{pro['text'][:500]}\n\nStrengthen your critique. Address their defense concisely (max 150 words).", PROVIDERS["opponent"], 20)

    # Moderator synthesizes
    all_args = f"PRO R1: {pro['text'][:400]}\nCON R1: {con['text'][:400]}"
    if "error" not in pro2: all_args += f"\nPRO R2: {pro2['text'][:300]}"
    if "error" not in con2: all_args += f"\nCON R2: {con2['text'][:300]}"

    synthesis = _call(
        f"Synthesize this debate into a balanced final answer. Original question: {prompt}\n\nDebate:\n{all_args}\n\nGive ONLY the final answer, incorporating the best points from both sides.",
        PROVIDERS["moderator"], 25
    )

    if "error" in synthesis:
        return {"text": pro["text"], "method": "debate-fallback", "note": "Moderator failed, using proponent argument"}

    return {
        "text": synthesis["text"],
        "method": f"debate-{rounds}r",
        "providers": [pro.get("provider"), con.get("provider"), synthesis.get("provider")],
        "rounds": rounds
    }

def level_3_mcv(prompt: str, rounds: int = 2) -> dict[str, Any]:
    """Full MCV: Debate + Verifier + Consensus."""
    # Run debate first
    debate_result = level_2_debate(prompt, rounds)
    if debate_result.get("method", "").startswith("self") or debate_result.get("method", "").startswith("direct"):
        return debate_result

    debate_text = debate_result["text"]

    # Verifier: fact-check and score
    verify = _call(
        f"Verify this answer for factual accuracy. Score 1-10. List any errors:\n\nQuestion: {prompt}\nAnswer: {debate_text[:1000]}\n\nFormat: SCORE: X/10\nERRORS: (list or 'none')",
        PROVIDERS["verifier"], 20
    )

    score = 7  # Default
    errors = "none"
    if "error" not in verify:
        vt = verify["text"]
        import re
        score_match = re.search(r'SCORE:\s*(\d+)', vt)
        if score_match: score = int(score_match.group(1))
        if "ERRORS:" in vt:
            errors = vt.split("ERRORS:")[1].strip()[:200]

    # Consensus: if score low, get second opinion
    if score < 7:
        second = _call(
            f"The following answer scored {score}/10 on accuracy. Provide a corrected version:\n\nQuestion: {prompt}\nOriginal: {debate_text[:800]}\nCritique: {errors[:300]}\n\nGive the corrected answer.",
            PROVIDERS["consensus"], 20
        )
        if "error" not in second:
            debate_text = second["text"]
            debate_result["method"] = "mcv-corrected"

    debate_result["verification"] = {"score": score, "errors": errors, "provider": verify.get("provider")}
    debate_result["method"] = f"mcv-{'corrected' if score < 7 else 'verified'}"

    return debate_result

def debate(prompt: str, level: int = 3) -> dict[str, Any]:
    """Main entry point. Auto-degrades through levels.
    
    Args:
        prompt: The question/topic
        level: Max level (0-3). Default 3 (full MCV).
    
    Returns:
        dict with 'text', 'method', 'latency_ms', 'cost'
    """
    t0 = time.time()

    levels = [
        (0, level_0_direct, "direct"),
        (1, level_1_self_critique, "self-critique"),
        (2, level_2_debate, "debate"),
        (3, level_3_mcv, "mcv"),
    ]

    result = None
    actual_level = 0

    for lvl, func, name in levels:
        if lvl > level:
            break
        try:
            result = func(prompt)
            actual_level = lvl
            if "error" not in result:
                break  # Success
        except Exception:
            continue  # Degrade to next level

    if result is None:
        result = {"text": "All debate levels failed. Please try again.", "method": "failed"}

    result["latency_ms"] = round((time.time() - t0) * 1000)
    result["cost"] = 0.0
    result["level_used"] = actual_level

    return result


if __name__ == "__main__":
    import sys
    r = debate(sys.argv[1] if len(sys.argv) > 1 else "What is Python?")
    print(json.dumps(r, ensure_ascii=False, indent=2))
