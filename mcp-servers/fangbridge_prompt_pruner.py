#!/usr/bin/env python3
"""FangBridge Prompt Pruner — LLMLingua-style via Ollama. 0€, saves 30-50% tokens."""
import json, sys, os, re, urllib.request

THRESHOLD = 0.85

def _embed(texts):
    try:
        data = json.dumps({"model":"all-minilm","input":texts[:20]}).encode()
        req = urllib.request.Request("http://localhost:11434/api/embed",
                                     data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read()).get("embeddings",[])
    except: return []

def _cos(a,b):
    if not a or not b: return 0
    d=sum(x*y for x,y in zip(a,b)); na=sum(x*x for x in a)**0.5; nb=sum(x*x for x in b)**0.5
    return d/(na*nb) if na*nb>0 else 0

def _density(s):
    w=re.findall(r'\b[a-z]{3,}\b',s.lower())
    return len(set(w))/len(w) if w else 0.5

def prune_prompt(text, threshold=None):
    th = threshold or THRESHOLD
    orig_c = len(text)
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', text) if len(s.strip())>=10]
    if len(sents)<=3: return {"pruned":text,"saved_pct":0,"reason":"too short"}
    
    embs = _embed(sents)
    if not embs or len(embs)!=len(sents): return {"pruned":text,"saved_pct":0,"reason":"embed failed"}
    
    dens = [_density(s) for s in sents]
    kept, kept_embs = [0], [embs[0]]
    
    for i in range(1,len(sents)):
        ms = max((_cos(embs[i],ke) for ke in kept_embs), default=0)
        if ms<th or dens[i]>0.7: kept.append(i); kept_embs.append(embs[i])
    
    max_rem = max(1,int(len(sents)*0.5))
    if len(sents)-len(kept)>max_rem:
        rem = [i for i in range(len(sents)) if i not in kept]
        rem.sort(key=lambda i:dens[i], reverse=True)
        kept.extend(rem[:max_rem])
    
    kept.sort()
    pruned = ' '.join(sents[i] for i in kept)
    sv = round((1-len(pruned)/max(orig_c,1))*100,1)
    return {"pruned":pruned,"original_chars":orig_c,"pruned_chars":len(pruned),
            "saved_pct":sv,"sentences_kept":len(kept),"sentences_original":len(sents)}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"prune_prompt","description":"LLMLingua-style prompt pruning via Ollama. Saves 30-50% tokens. 0€.",
             "inputSchema":{"type":"object","properties":{"text":{"type":"string"},"threshold":{"type":"number"}},"required":["text"]}},
        ]}}
    if m=="tools/call" and p.get("name")=="prune_prompt":
        r = prune_prompt(p.get("arguments",{}).get("text",""), p.get("arguments",{}).get("threshold"))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
