#!/usr/bin/env python3
"""
FangBridge Decide — Typed decision engine (Jev-style) via free providers.
State (text/JSON) -> typed decision with probability. No local model needed.

Tools:
  fang_decide   — binary yes/no or choose among options, with confidence
  fang_classify — classify into categories with probabilities
  fang_verify   — verify a claim: TRUE/FALSE + confidence
  fang_score    — rate item on 1-10 scale

Confidence: ensemble of 2 free providers (agreement = probability signal),
plus model self-assessed confidence. No logits access needed.
"""
import json
import os
import re
import subprocess
import threading
import time

GATEWAY = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")

# ═══ GATEWAY CALL ═══
def _call(prompt: str, provider: str = "pollinations", timeout: int = 25) -> str:
    """Call gateway, return plain text answer."""
    params = {"name": "llm_gateway_call", "arguments": {"prompt": prompt, "provider": provider}}
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":params})
    try:
        r = subprocess.run(["python3", GATEWAY], input=payload+"\n",
                          capture_output=True, text=True, timeout=timeout)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    data = json.loads(text) if isinstance(text, str) else text
                    if isinstance(data, dict):
                        inner = data.get("text", "")
                        if isinstance(inner, str) and inner.startswith("{"):
                            try:
                                nested = json.loads(inner)
                                return nested.get("answer", nested.get("text", str(nested)))
                            except: pass
                        return inner
            except: pass
    except Exception:
        pass
    return ""

# ═══ DECISION PROMPT ═══
def _decision_prompt(state, question, options):
    opt_list = "\n".join(f"  {i+1}. {o}" for i, o in enumerate(options))
    return f"""You are a decision engine. Read the state and question, then choose EXACTLY ONE option.

STATE:
{state}

QUESTION:
{question}

OPTIONS:
{opt_list}

Output STRICTLY in this exact format, nothing else:
DECISION: <copy the chosen option text exactly>
CONFIDENCE: <integer 0-100>
REASON: <one short line>"""

# ═══ PARSE ═══
def _parse(text: str, options) -> dict:
    """Extract DECISION + CONFIDENCE + REASON from model output."""
    decision = ""
    confidence = 0
    reason = ""
    for line in text.split("\n"):
        l = line.strip()
        if l.upper().startswith("DECISION:"):
            decision = l.split(":", 1)[1].strip()
        elif l.upper().startswith("CONFIDENCE:"):
            m = re.search(r"\d+", l.split(":", 1)[1])
            if m: confidence = int(m.group())
        elif l.upper().startswith("REASON:"):
            reason = l.split(":", 1)[1].strip()

    # Match decision against options (fuzzy)
    matched = None
    if decision:
        for o in options:
            if o.lower() in decision.lower() or decision.lower() in o.lower():
                matched = o
                break
    if matched is None:
        # Try first-letter match (A/B/C)
        m = re.match(r"^([A-Za-z])", decision)
        if m:
            idx = ord(m.group(1).upper()) - ord('A')
            if 0 <= idx < len(options):
                matched = options[idx]
    if matched is None:
        # Constraint violated: decision non corrisponde a nessuna opzione.
        # Segnala INVALID — il chiamante ritenterà invece di usare output spazzatura.
        return {"decision": decision or options[0], "confidence": confidence,
                "reason": reason, "valid": False}

    return {"decision": matched, "confidence": confidence, "reason": reason, "valid": True}

# ═══ ENSEMBLE: 2 providers for probability ═══
_REINFORCED = ("\n\nCRITICAL: your previous answer was rejected because it did not "
               "match any option. Output EXACTLY one option from the list in the DECISION field.")

def _ensemble(state, question, options) -> dict:
    """Run 2 providers in parallel with retry-on-invalid, compute agreement."""
    prompt = _decision_prompt(state, question, options)
    results = [None, None]

    def run(idx, provider):
        attempts = 0
        for attempt in range(2):  # max 2 tentativi per provider
            attempts += 1
            p = prompt if attempt == 0 else prompt + _REINFORCED
            parsed = _parse(_call(p, provider), options)
            if parsed.get("valid", False) or attempt == 1:
                parsed["_attempts"] = attempts
                results[idx] = parsed
                return
            time.sleep(1.5)  # stagger prima del retry (rispetta il burst limiter)

    t1 = threading.Thread(target=run, args=(0, "pollinations"))
    t2 = threading.Thread(target=run, args=(1, "cloudflare"))
    t1.start(); t2.start()
    t1.join(timeout=45); t2.join(timeout=45)

    valid = [r for r in results if r is not None and r.get("valid", False)]
    if not valid:
        invalid = [r for r in results if r is not None]
        return {"error": "Nessun output valido dopo retry (vincolo violato da entrambi i provider)",
                "decision": None, "probability": 0,
                "attempts_total": sum(r.get("_attempts", 0) for r in invalid)}

    # Agreement
    if len(valid) == 2 and valid[0]["decision"] == valid[1]["decision"]:
        agree = True
        avg_conf = (valid[0]["confidence"] + valid[1]["confidence"]) // 2
    else:
        agree = False
        avg_conf = max(r["confidence"] for r in valid)

    # Probability from agreement + confidence
    if agree:
        probability = round(0.5 + avg_conf / 200, 2)  # 50% + up to 50% = 50-100%
    else:
        probability = round(avg_conf / 200, 2)  # disagreement caps at <50%

    primary = valid[0]
    return {
        "decision": primary["decision"],
        "probability": probability,
        "confidence": avg_conf,
        "agreement": agree,
        "reason": primary["reason"],
        "providers": len(valid),
        "alternatives": [r["decision"] for r in valid if r["decision"] != primary["decision"]]
    }

# ═══ PUBLIC TOOLS ═══
def decide(state: str, question: str, options: list = None) -> dict:
    """Binary or multi-option decision with probability."""
    if not options:
        options = ["YES", "NO"]
    result = _ensemble(state, question, options)
    return result

def classify(text: str, categories: list) -> dict:
    """Classify text into one of the categories."""
    if not categories or len(categories) < 2:
        return {"error": "Serve almeno 2 categorie"}
    state = "CLASSIFY the following text"
    result = _ensemble(state, text, categories)
    return result

def verify(claim: str, context: str = "") -> dict:
    """Verify a claim: TRUE/FALSE with confidence."""
    state = context if context else "Verify the following claim for factual accuracy"
    options = ["TRUE", "FALSE"]
    result = _ensemble(state, claim, options)
    return result

def score(item: str, criteria: str = "quality", scale: int = 10) -> dict:
    """Rate item on 1-10 scale."""
    options = [str(i) for i in range(1, scale+1)]
    state = f"Rate the following on {criteria} (1=worst, {scale}=best)"
    result = _ensemble(state, item, options)
    return result

# ═══ MCP HANDLER ═══
TOOLS = [
    ("fang_decide", "Typed decision (Jev-style): binary YES/NO or choose among options, with probability from 2-provider ensemble. Use for decisions, approvals, gate checks.", {"state":"str","question":"str","options":"list"}),
    ("fang_classify", "Classify text into one of the given categories with probability.", {"text":"str","categories":"list"}),
    ("fang_verify", "Verify a claim: TRUE/FALSE with confidence. Use for fact-checking.", {"claim":"str","context":"str"}),
    ("fang_score", "Rate an item on a 1-10 scale with criteria.", {"item":"str","criteria":"str","scale":"int"}),
]

def handle(req: dict) -> dict:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)

    if m == "tools/list":
        tools_out = []
        for name, desc, params in TOOLS:
            props = {}
            reqd = []
            for pname, ptype in params.items():
                props[pname] = {"type": ptype if ptype != "list" else "array",
                               "items": {"type": "string"} if ptype == "list" else None,
                               "description": pname}
                if pname in ("state", "question", "text", "claim", "item"):
                    reqd.append(pname)
            for pname in props:
                if props[pname].get("items") is None and "items" in props[pname]:
                    del props[pname]["items"]
            schema = {"type":"object","properties":props}
            if reqd: schema["required"] = reqd
            tools_out.append({"name":name,"description":desc,"inputSchema":schema})
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":tools_out}}

    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        try:
            if t == "fang_decide":
                r = decide(a.get("state",""), a.get("question",""), a.get("options"))
            elif t == "fang_classify":
                r = classify(a.get("text",""), a.get("categories", []))
            elif t == "fang_verify":
                r = verify(a.get("claim",""), a.get("context",""))
            elif t == "fang_score":
                r = score(a.get("item",""), a.get("criteria","quality"), a.get("scale",10))
            else:
                return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601}}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, ensure_ascii=False)}]}}
        except Exception as e:
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"error":str(e)[:200]})}]}}

    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
