#!/usr/bin/env python3
"""FangBridge Ollama Background — Code Review, Knowledge Extract, Doc Summarizer, Health Narrator. 0€."""
import json
import os
import subprocess

OLLAMA = "http://localhost:11434/api/generate"

def ollama(prompt, model="gemma3:1b", max_tokens=300):
    try:
        data = json.dumps({"model":model,"prompt":prompt,"stream":False,"options":{"num_predict":max_tokens,"temperature":0.3}}).encode()
        import urllib.request
        req = urllib.request.Request(OLLAMA, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read()).get("response","")
    except: return ""

def codereview():
    """Review git diff via Ollama."""
    r = subprocess.run("git diff --stat HEAD~1 2>/dev/null | head -20", shell=True, capture_output=True, text=True, timeout=10)
    diff = r.stdout.strip()
    if not diff: return {"status":"no changes"}
    review = ollama(f"Review this git diff concisely. Only flag issues:\n{diff[:2000]}")
    return {"status":"reviewed", "files_changed": len(diff.split('\n')), "review": review[:500]}

def knowledge_extract():
    """Extract cross-session insights from memory."""
    mem = os.path.expanduser("~/.deepseek/memory.md")
    if not os.path.exists(mem): return {"status":"no memory"}
    with open(mem) as f: content = f.read()[:3000]
    insights = ollama(f"Extract 3 key insights from this memory. One line each:\n{content}", max_tokens=200)
    return {"status":"extracted", "insights": insights[:500]}

def doc_summarize():
    """Summarize documents in americo/."""
    americo = os.path.expanduser("~/Documents/americo")
    if not os.path.exists(americo): return {"status":"no documents"}
    docs = [f for f in os.listdir(americo) if f.endswith(('.docx','.odt'))][:5]
    if not docs: return {"status":"no docs found"}
    summaries = {}
    for doc in docs[:3]:
        path = os.path.join(americo, doc)
        try:
            from markitdown import MarkItDown
            text = MarkItDown().convert(path).text_content[:2000]
            summaries[doc] = ollama(f"Summarize this document in 1 line:\n{text}", max_tokens=100)[:200]
        except: summaries[doc] = "conversion failed"
    return {"status":"summarized", "documents": len(docs), "summaries": summaries}

def health_narrate():
    """Turn system health into natural language."""
    r = subprocess.run("free -m|grep Mem|awk '{print $3,$2,$4}'", shell=True, capture_output=True, text=True)
    ram = r.stdout.strip()
    caps = os.path.expanduser("~/.deepseek/data/capabilities.json")
    mode = json.load(open(caps)).get("mode","?") if os.path.exists(caps) else "?"
    narrative = ollama(f"System: RAM used {ram.split()[0] if ram else '?'}MB. Mode: {mode}. Write 1 sentence health report.", max_tokens=100)
    return {"status":"narrated", "ram": ram, "mode": mode, "narrative": narrative[:300]}

if __name__ == "__main__":
    import sys
    task = sys.argv[1] if len(sys.argv)>1 else "all"
    results = {}
    if task in ("all","codereview"): results["codereview"] = codereview()
    if task in ("all","knowledge"): results["knowledge"] = knowledge_extract()
    if task in ("all","docs"): results["docs"] = doc_summarize()
    if task in ("all","health"): results["health"] = health_narrate()
    print(json.dumps(results, indent=2))
