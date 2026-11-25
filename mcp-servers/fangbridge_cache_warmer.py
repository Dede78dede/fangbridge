#!/usr/bin/env python3
"""FangBridge Cache Pre-Warmer — Pre-calcola embedding skill. 0€, ~100 MB RAM."""
import json, os, time, urllib.request

REGISTRY = os.path.expanduser("~/.deepseek/data/skill_registry.json")
CHROMA_DIR = os.path.expanduser("~/.deepseek/data/chromadb")
OLLAMA_EMBED = "http://localhost:11434/api/embed"

def warm_cache():
    results = {"skills_embedded": 0, "chroma_added": 0, "ms": 0}
    t0 = time.time()
    
    try:
        with open(REGISTRY) as f: reg = json.load(f)
    except: return {"error": "registry not found"}
    
    skills = reg.get("skills", {})
    
    # Embed uncached skills
    for name in list(skills.keys())[:20]:
        info = skills[name]
        if info.get("embedding"): continue
        desc = info.get("description", name)
        try:
            data = json.dumps({"model":"all-minilm","input":f"{name}: {desc}"[:500]}).encode()
            req = urllib.request.Request(OLLAMA_EMBED, data=data, headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                emb = json.loads(r.read()).get("embeddings", [[]])[0]
            if emb:
                skills[name]["embedding"] = emb
                results["skills_embedded"] += 1
        except: pass
    
    if results["skills_embedded"] > 0:
        with open(REGISTRY, 'w') as f: json.dump(reg, f, indent=2)
    
    # Sync with ChromaDB
    try:
        import chromadb
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        collection = client.get_or_create_collection("skill_embeddings")
        for name, info in list(skills.items())[:50]:
            emb = info.get("embedding", [])
            if emb and len(emb) > 0:
                existing = collection.get(ids=[name])
                if not existing.get("ids") or len(existing["ids"]) == 0:
                    collection.add(documents=[f"{name}: {info.get('description','')[:200]}"], ids=[name], embeddings=[emb])
                    results["chroma_added"] += 1
    except: pass
    
    results["ms"] = int((time.time() - t0) * 1000)
    return results

if __name__ == "__main__":
    r = warm_cache()
    print(f"[cache-warmer] Embedded {r.get('skills_embedded',0)} skills, ChromaDB +{r.get('chroma_added',0)}, {r.get('ms',0)}ms")
