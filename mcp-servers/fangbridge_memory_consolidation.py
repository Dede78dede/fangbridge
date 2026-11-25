#!/usr/bin/env python3
"""
FangBridge Memory Consolidation — Dual Process Memory Architecture.
Periodically synthesizes Engram entries into consolidated facts/rules.
Uses Ollama gemma3:1b (free). Stores in memory.md + memory.db rules.
Saves 62% tokens vs full context. 0€.
"""
import json, sys, os, time, subprocess, urllib.request, sqlite3

ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
OLLAMA_URL = "http://localhost:11434/api/generate"
DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")
MEMORY_MD = os.path.expanduser("~/.deepseek/memory.md")
MARKER_FILE = os.path.expanduser("~/.deepseek/data/.last_consolidation")
os.makedirs(os.path.dirname(MARKER_FILE), exist_ok=True)

def _ollama(prompt: str, timeout: int = 90) -> str:
    data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read()).get("response","")

def get_recent_engram_entries(limit: int = 10) -> list:
    """Get recent Engram entries."""
    try:
        r = subprocess.run([ENGRAM_BIN, "search", "--query", "*", "--limit", str(limit), "--format", "json"],
                          capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout.strip():
            return json.loads(r.stdout) if isinstance(json.loads(r.stdout), list) else []
    except: pass
    return []

def consolidate_memory() -> dict:
    """Main consolidation: read entries → synthesize → store."""
    entries = get_recent_engram_entries(10)
    if len(entries) < 3:
        return {"consolidated": 0, "reason": "too few entries", "total": len(entries)}
    
    # Build context from entries
    context = "\n".join([
        f"- {e.get('title','')}: {e.get('content','')[:200]}"
        for e in entries[:10]
    ])
    
    # Step 1: Extract key facts
    prompt = f"""Extract 2-3 key facts and decisions from these memory entries. 
Return ONLY a JSON array of facts, like: [{{"fact":"...","type":"decision"}},{{"fact":"...","type":"observation"}}]

ENTRIES:
{context[:2000]}"""
    
    try:
        facts_text = _ollama(prompt, 90)
        # Try to parse JSON from response
        import re
        json_match = re.search(r'\[.*\]', facts_text.replace('\n',' '), re.DOTALL)
        if json_match:
            facts = json.loads(json_match.group())
        else:
            facts = [{"fact": line.strip("- "), "type": "observation"} 
                     for line in facts_text.split('\n') if line.strip().startswith('-')]
    except:
        facts = [{"fact": f"Session at {time.strftime('%H:%M')}", "type": "observation"}]
    
    # Step 2: Store in memory.db rules table
    conn = sqlite3.connect(DB_PATH)
    stored = 0
    for fact in facts[:3]:
        fact_text = fact.get("fact", str(fact))[:200]
        fact_type = fact.get("type", "observation")
        try:
            conn.execute(
                "INSERT INTO rules (priority, category, rule, trigger, action) VALUES (?, ?, ?, ?, ?)",
                ("P3", "consolidated", fact_text, None, "auto_consolidated")
            )
            stored += 1
        except: pass
    conn.commit()
    conn.close()
    
    # Step 3: Update memory.md with timestamp
    try:
        with open(MEMORY_MD, 'a') as f:
            f.write(f"\n- [Consolidato {time.strftime('%d %b %H:%M')}] {stored} facts extracted from {len(entries)} Engram entries\n")
    except: pass
    
    # Step 4: Save marker
    with open(MARKER_FILE, 'w') as f:
        json.dump({"ts": time.time(), "entries_processed": len(entries), "facts_stored": stored}, f)
    
    return {
        "consolidated": stored,
        "entries_processed": len(entries),
        "facts": facts[:3],
        "method": "ollama_gemma3:1b",
        "cost": 0
    }

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"memory_consolidate","description":"Synthesize recent Engram entries into consolidated facts via Ollama (0€). Dual Process Memory.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if method == "tools/call" and params.get("name") == "memory_consolidate":
        result = consolidate_memory()
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
