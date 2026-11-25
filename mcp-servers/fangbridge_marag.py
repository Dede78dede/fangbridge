#!/usr/bin/env python3
"""
FangBridge MA-RAG — Multi-Agent RAG pipeline (Planner→Extractor→QA).
Orchestrates 3 agents via Ollama (free) + ECC agent_open.
Implements the MA-RAG pattern from research (ICLR 2025).
"""
import json, sys, os, time, subprocess, urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def _ollama(model: str, prompt: str, timeout: int = 60) -> str:
    data = json.dumps({"model":model,"prompt":prompt,"stream":False}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read()).get("response","")

def marag_pipeline(query: str) -> dict:
    """MA-RAG multi-agent pipeline."""
    start = time.time()
    steps = {}
    
    # Step 1: Planner (gemma3:1b) — decomposes the task
    try:
        plan_prompt = f"""You are a task planner. Decompose this task into 2-3 sub-steps.
Return ONLY a numbered list, one step per line.
TASK: {query[:500]}"""
        plan_text = _ollama("gemma3:1b", plan_prompt, 90)
        sub_steps = [l.strip() for l in plan_text.split('\n') if l.strip() and (l[0].isdigit() or l.startswith('-'))]
        steps["planner"] = {"model":"gemma3:1b","sub_steps":len(sub_steps),"plan":sub_steps[:3],"cost":0}
    except:
        steps["planner"] = {"error":"failed"}
        sub_steps = [query]
    
    # Step 2: Extractor (tinyllama) — gets info for each sub-step
    extracted = []
    try:
        for i, step in enumerate(sub_steps[:2]):
            ext_prompt = f"Extract key information to answer: {step}\nContext: {query[:500]}"
            info = _ollama("tinyllama:1.1b", ext_prompt, 60)
            extracted.append({"step":step[:80],"info":info[:300]})
        steps["extractor"] = {"model":"tinyllama:1.1b","extracted":len(extracted),"cost":0}
    except:
        steps["extractor"] = {"error":"failed"}
    
    # Step 3: QA (gemma3:1b) — synthesizes final answer
    try:
        context = "\n".join([e["info"] for e in extracted])
        qa_prompt = f"Synthesize a final answer using this context:\n{context[:1000]}\n\nOriginal query: {query[:300]}"
        answer = _ollama("gemma3:1b", qa_prompt, 90)
        steps["qa"] = {"model":"gemma3:1b","answer_length":len(answer),"cost":0}
    except:
        steps["qa"] = {"error":"failed"}
        answer = query
    
    elapsed = round((time.time() - start) * 1000)
    
    return {
        "query": query[:200],
        "steps": steps,
        "answer": answer[:1000] if 'answer' in dir() else "",
        "elapsed_ms": elapsed,
        "total_cost": 0,
        "pattern": "MA-RAG (Planner→Extractor→QA)"
    }

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"marag_pipeline","description":"MA-RAG multi-agent pipeline: Planner→Extractor→QA. All free via Ollama.",
             "inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
        ]}}
    if method == "tools/call" and params.get("name") == "marag_pipeline":
        result = marag_pipeline(params.get("arguments",{}).get("query",""))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
