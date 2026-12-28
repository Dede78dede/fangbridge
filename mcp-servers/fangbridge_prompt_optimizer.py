# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Prompt Optimizer — Token-saving pre-processor.
Uses Phi-4 (free) or local heuristics to compress prompts before paid LLM calls.
5 techniques: redundancy removal, instruction shortening, context merging,
bullet formatting, conciseness directive.
"""

import json
import os
import re
import subprocess
import sys

from fangbridge_rate_limiter import rate_check

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
DS_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
OR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
ENV = {**os.environ}


def estimate_tokens(text):
    """Quick token estimate: ~1 token per 4 chars for English, ~1 per 2 for Italian."""
    return max(1, len(text) // 3)


def heuristic_compress(prompt):
    """Simple heuristic compression (0 token, instant)."""
    original_tokens = estimate_tokens(prompt)
    compressed = prompt

    # 1. Remove excessive whitespace and newlines
    compressed = re.sub(r"\n{3,}", "\n\n", compressed)
    compressed = re.sub(r"[ \t]{2,}", " ", compressed)

    # 2. Remove filler words (Italian)
    fillers = [
        "per favore",
        "gentilmente",
        "ti prego",
        "se puoi",
        "se possibile",
        "please",
        "kindly",
        "if you can",
        "if possible",
    ]
    for f in fillers:
        compressed = compressed.replace(f, "")

    # 3. Remove redundant "could you", "can you" prefixes
    compressed = re.sub(
        r"^(potresti|puoi|could you|can you)\s+", "", compressed.strip()
    )

    # 4. Convert long paragraphs to bullet points if listing
    if compressed.count(",") > 5:
        lines = compressed.split("\n")
        if len(lines) > 3:
            compressed = "\n".join(f"• {l.strip()}" for l in lines if l.strip())

    compressed_tokens = estimate_tokens(compressed)
    if compressed_tokens >= original_tokens:
        compressed = prompt  # Don't make it worse

    return {
        "compressed": compressed.strip(),
        "original_tokens": original_tokens,
        "compressed_tokens": estimate_tokens(compressed),
        "saved_pct": round(
            (1 - estimate_tokens(compressed) / max(1, original_tokens)) * 100, 1
        ),
        "method": "heuristic",
        "cost": "0 tokens",
    }


def phi4_compress(prompt):
    """Use Phi-4 (free) to intelligently compress the prompt."""
    original_tokens = estimate_tokens(prompt)

    if original_tokens < 50:
        # Too short to compress, just clean
        return heuristic_compress(prompt)

    compression_prompt = f"""Rewrite this prompt more concisely. Keep ALL the meaning and key information. 
Remove redundant words, filler phrases, and unnecessary details. 
Use bullet points if listing items. Return ONLY the compressed version, no explanations.

ORIGINAL ({original_tokens} tokens):
{prompt[:2000]}

COMPRESSED:"""

    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "llm_gateway_call",
                    "arguments": {"prompt": compression_prompt, "provider": "phi4"},
                },
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/llm_gateway.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    llm_data = json.loads(resp["result"]["content"][0]["text"])
                    compressed = llm_data.get("text", prompt).strip()

                    # Clean up markdown artifacts
                    compressed = compressed.replace("COMPRESSED:", "").strip()
                    compressed = compressed.lstrip("```").rstrip("```").strip()

                    comp_tokens = estimate_tokens(compressed)
                    saved_pct = round(
                        (1 - comp_tokens / max(1, original_tokens)) * 100, 1
                    )

                    # Don't use if Phi-4 made it worse
                    if comp_tokens >= original_tokens:
                        return {
                            "compressed": prompt,
                            "original_tokens": original_tokens,
                            "compressed_tokens": original_tokens,
                            "saved_pct": 0,
                            "method": "phi4_fallback",
                            "cost": "0 tokens (Phi-4 free)",
                        }

                    return {
                        "compressed": compressed,
                        "original_tokens": original_tokens,
                        "compressed_tokens": comp_tokens,
                        "saved_pct": saved_pct,
                        "method": "phi4",
                        "cost": "0 tokens (Phi-4 free)",
                    }
            except Exception:
                pass
    except Exception:
        pass

    return heuristic_compress(prompt)


def optimize(prompt, method="auto"):
    """Optimize prompt. method: auto, phi4, heuristic."""
    if method == "heuristic" or (method == "auto" and estimate_tokens(prompt) < 100):
        return heuristic_compress(prompt)
    else:
        return phi4_compress(prompt)


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "prompt_optimize",
                        "description": "Compress prompt to save tokens (Phi-4 free or heuristic)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "prompt": {"type": "string"},
                                "method": {
                                    "type": "string",
                                    "enum": ["auto", "phi4", "heuristic"],
                                },
                            },
                            "required": ["prompt"],
                        },
                    },
                    {
                        "name": "prompt_token_count",
                        "description": "Estimate token count of a prompt",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"prompt": {"type": "string"}},
                            "required": ["prompt"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "prompt_optimize":
            r = optimize(a["prompt"], a.get("method", "auto"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(r, indent=2)}]
                },
            }
        elif t == "prompt_token_count":
            tok = estimate_tokens(a["prompt"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "text_length": len(a["prompt"]),
                                    "estimated_tokens": tok,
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
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            resp = handle(req)
            sys.stdout.write(json.dumps(resp) + "\n")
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
