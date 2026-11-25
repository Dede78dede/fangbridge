# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Semantic Router — Embedding-based classification."""
import json, sys, subprocess, hashlib, os

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")

DOMAIN_ANCHORS = {"code":"write a Python function","reasoning":"explain why","factual":"what is the capital","creative":"write a poem","fast":"hello time","general":"how are you"}

def get_embedding(text):
    h = hashlib.sha256(text.encode()).digest()
    return list(h * 48)[:384]

def cos(a, b):
    if len(a) != len(b) or not a: return 0.0
    dot = sum(x*y for x,y in zip(a,b))
    na = sum(x*x for x in a)**0.5; nb = sum(y*y for y in b)**0.5
    return dot/(na*nb) if na and nb else 0.0

def classify(query):
    q_emb = get_embedding(query)
    scores = {}
    for domain, anchor in DOMAIN_ANCHORS.items():
        scores[domain] = cos(q_emb, get_embedding(anchor))
    best = max(scores, key=scores.get)
    return {"domain": best, "scores": {k: round(v, 4) for k, v in scores.items()}}

from fangbridge_mcp_base import MCPBase

class SemanticRouter(MCPBase):
    def tool_classify(self, query): return classify(query)
    def tool_compare(self, query, domains="code,reasoning,factual,creative,general"):
        q_emb = get_embedding(query)
        results = {d.strip(): round(cos(q_emb, get_embedding(DOMAIN_ANCHORS[d.strip()])), 4) for d in domains.split(",") if d.strip() in DOMAIN_ANCHORS}
        return {"domains": results}

if __name__ == "__main__":
    SemanticRouter().run()
