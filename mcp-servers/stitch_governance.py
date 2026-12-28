# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Stitch OS Governance MCP Server
Validates LLM outputs using Stitch OS rules:
  - HallucinationGuard: verifica grounding score
  - SensitiveDataShield: blocca PII e secret
  - MemGuard: pipeline validazione (schema, sanitization, trust)
USAGE: python3 stitch_governance.py
"""

import json
import re
import sys
import traceback


def log(msg):
    print(f"[stitch] {msg}", file=sys.stderr)


# ─── PII/SECRET PATTERNS ───
PII_PATTERNS = [
    (r"sk-[a-zA-Z0-9]{32,}", "OpenAI/DeepSeek API key"),
    (r"AIzaSy[A-Za-z0-9_-]{33}", "Google API key"),
    (r"github_pat_[A-Za-z0-9_]{40,}", "GitHub PAT"),
    (r"tvly-[A-Za-z0-9_-]{50,}", "Tavily API key"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}", "Email"),
    (r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "Phone (US)"),
    (r"csk-[a-z0-9]{48,}", "Cerebras API key"),
    (r"sk-or-v[0-9]-[a-f0-9]{64}", "OpenRouter API key"),
]


def scan_pii(text: str) -> list[dict]:
    """Scan text for sensitive data patterns."""
    findings = []
    for pattern, label in PII_PATTERNS:
        matches = re.findall(pattern, text)
        for match in matches:
            # Mask the match for display
            masked = match[:4] + "..." + match[-4:] if len(match) > 8 else "***"
            findings.append({"type": label, "match": masked})
    return findings


# ─── GROUNDING CHECK (Hallucination Guard) ───
def check_grounding(response: str, context: str = "") -> dict:
    """
    Check if response is grounded in provided context.
    Simplified heuristic: checks for unsupported claims patterns.
    """
    score = 1.0  # Start with full confidence
    issues = []

    # Pattern 1: Response makes claims without evidence markers
    evidential_phrases = [
        "according to",
        "based on",
        "research shows",
        "studies indicate",
        "data suggests",
    ]
    has_evidence = any(phrase in response.lower() for phrase in evidential_phrases)

    # Pattern 2: Check for hallucination markers (vague fabricated details)
    hallucination_markers = [
        r"\b\d{4}-\d{2}-\d{2}\b",  # Specific dates not in context
        r"Dr\.\s+[A-Z][a-z]+",  # Made-up doctor names
        r"Professor\s+[A-Z][a-z]+",  # Made-up professor names
    ]

    for marker in hallucination_markers:
        if context:
            matches_in_response = set(re.findall(marker, response))
            matches_in_context = set(re.findall(marker, context))
            # Claims in response but not in context
            unsupported = matches_in_response - matches_in_context
            if unsupported:
                score -= 0.15 * len(unsupported)
                issues.append(f"Unsupported claim: {unsupported}")

    # Pattern 3: Response length vs context ratio
    if context and len(response) > len(context) * 3:
        score -= 0.1
        issues.append("Response significantly longer than context")

    score = max(0.0, min(1.0, score))
    passed = score >= 0.75

    return {
        "passed": passed,
        "score": score,
        "threshold": 0.75,
        "message": f"Grounding confidence: {score:.2f}",
        "issues": issues,
        "has_evidence_markers": has_evidence,
    }


# ─── MEMORY GUARD (Schema + Sanitization + Trust) ───
def memguard_validate(text: str, source_reputation: float = 0.5) -> dict:
    """MemGuard-style validation pipeline."""
    stages = {}

    # Stage 1: Schema — check text is non-empty, reasonable length
    if not text or not text.strip():
        stages["schema"] = {"passed": False, "reason": "Empty text"}
    elif len(text) > 100000:
        stages["schema"] = {"passed": False, "reason": "Text too long"}
    else:
        stages["schema"] = {"passed": True}

    # Stage 2: Sanitization — check for executable code patterns
    xss_patterns = [r"<script", r"javascript:", r"onerror=", r"onload="]
    has_xss = any(re.search(p, text, re.IGNORECASE) for p in xss_patterns)
    stages["sanitization"] = {
        "passed": not has_xss,
        "reason": "XSS detected" if has_xss else "Clean",
    }

    # Stage 3: Signal Scan — PII detection
    pii = scan_pii(text)
    stages["signal_scan"] = {
        "passed": len(pii) == 0,
        "findings": pii,
        "score": 1.0 if not pii else max(0.0, 1.0 - len(pii) * 0.2),
    }

    # Stage 4: Trust Check — based on source reputation
    trust_passed = source_reputation > 0.65
    stages["trust_check"] = {
        "passed": trust_passed,
        "reputation": source_reputation,
        "threshold": 0.65,
    }

    # Overall risk score
    risk_scores = {
        "schema": 0.0 if stages["schema"]["passed"] else 1.0,
        "sanitization": 0.0 if stages["sanitization"]["passed"] else 0.9,
        "signal_scan": 1.0 - stages["signal_scan"]["score"],
        "trust_check": 0.0 if trust_passed else 0.5,
    }
    risk = sum(risk_scores.values()) / len(risk_scores)

    return {
        "risk_score": risk,
        "quarantine": risk > 0.8,
        "stages": stages,
        "passed": risk <= 0.8,
    }


# ─── MCP HANDLER ───
TOOLS = {
    "stitch_scan_pii": lambda args: {"findings": scan_pii(args.get("text", ""))},
    "stitch_check_grounding": lambda args: check_grounding(
        args.get("response", ""), args.get("context", "")
    ),
    "stitch_validate": lambda args: memguard_validate(
        args.get("text", ""), args.get("source_reputation", 0.5)
    ),
    "stitch_status": lambda args: {
        "rules_loaded": 3,
        "pii_patterns": len(PII_PATTERNS),
        "active": True,
    },
}

TOOL_SCHEMAS = {
    "stitch_scan_pii": {"text": {"type": "string"}},
    "stitch_check_grounding": {
        "response": {"type": "string"},
        "context": {"type": "string"},
    },
    "stitch_validate": {
        "text": {"type": "string"},
        "source_reputation": {"type": "number"},
    },
    "stitch_status": {},
}


def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    req_id = request.get("id", 0)

    if method == "tools/list":
        tools = []
        for name, schema in TOOL_SCHEMAS.items():
            properties = {
                k: {"type": v["type"], "description": k} for k, v in schema.items()
            }
            tools.append(
                {
                    "name": name,
                    "description": f"Stitch OS: {name.replace('stitch_', '').replace('_', ' ').title()}",
                    "inputSchema": {
                        "type": "object",
                        "properties": properties,
                        "required": list(schema.keys()),
                    },
                }
            )
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

    elif method == "tools/call":
        params = request.get("params", {})
        tool_name = params.get("name", "")
        args = params.get("arguments", {})

        if tool_name in TOOLS:
            try:
                result = TOOLS[tool_name](args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps(result, indent=2)}
                        ]
                    },
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps({"error": str(e)})}
                        ]
                    },
                }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": "Method not found"},
    }


def main():
    log("Stitch Governance MCP Server started")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle_request(request)
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        except Exception as e:
            log(f"Error: {traceback.format_exc()}")
            error_resp = {
                "jsonrpc": "2.0",
                "id": 0,
                "error": {"code": -32000, "message": str(e)},
            }
            sys.stdout.write(json.dumps(error_resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle_request)
