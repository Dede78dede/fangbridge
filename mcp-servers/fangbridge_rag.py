#!/usr/bin/env python3
"""FangBridge RAG — ricerca semantica locale su documenti.
Zero dipendenze: embedding via Ollama all-minilm (HTTP), vector store in JSON,
cosine similarity in puro Python. Per poche centinaia di chunk è equivalente
a ChromaDB senza il peso.

Tools:
  rag_index(path, collection)  — indicizza .md/.txt in chunk ~500 parole
  rag_query(question, k)       — top-k chunk rilevanti per similarità coseno
"""
import json, sys, os, math, re, urllib.request

STORE = os.path.expanduser("~/.deepseek/data/rag_index.json")
OLLAMA_EMBED = "http://localhost:11434/api/embed"
MODEL = "all-minilm"

# ═══ EMBEDDING (Ollama, locale, 0€) ═══
def _embed(text: str) -> list:
    payload = json.dumps({"model": MODEL, "input": text[:4000]}).encode()
    req = urllib.request.Request(OLLAMA_EMBED, data=payload,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())
    return data["embeddings"][0]

# ═══ CHUNKING (500 parole, overlap 50) ═══
def _chunk_text(text: str, size: int = 500, overlap: int = 50) -> list:
    words = text.split()
    if len(words) <= size:
        return [text]
    chunks = []
    step = size - overlap
    for i in range(0, len(words) - size + 1, step):
        chunks.append(" ".join(words[i:i + size]))
    return chunks

# ═══ COSINE SIMILARITY (puro Python) ═══
def _cosine(a: list, b: list) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0

# ═══ STORE (JSON persistente) ═══
def _load() -> dict:
    try:
        with open(STORE) as f:
            return json.load(f)
    except Exception:
        return {"collections": {}}

def _save(data: dict):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    with open(STORE, "w") as f:
        json.dump(data, f)

# ═══ SENSITIVE FILES (mai indicizzare chiavi/token/segreti) ═══
SENSITIVE_DIRS = {"key deepseek", "secrets", ".ssh", ".gnupg", ".pki"}
SENSITIVE_WORDS = ("key", "token", "secret", "credential", "password", "api-key")

def _is_sensitive(fpath: str) -> bool:
    parts = fpath.split(os.sep)
    if any(d in SENSITIVE_DIRS for d in parts):
        return True
    name = os.path.basename(fpath).lower()
    return any(w in name for w in SENSITIVE_WORDS)

# ═══ TOOLS ═══
def rag_index(path: str, collection: str = "default") -> dict:
    path = os.path.expanduser(path)
    data = _load()
    coll = data["collections"].setdefault(collection, {"chunks": []})
    existing = {c["id"] for c in coll["chunks"]}
    
    added = 0
    if os.path.isdir(path):
        for dirpath, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SENSITIVE_DIRS]
            for f in sorted(files):
                if f.endswith((".md", ".txt")):
                    fpath = os.path.join(dirpath, f)
                    if not _is_sensitive(fpath):
                        added += _index_file(fpath, coll, existing)
    elif os.path.isfile(path):
        if not _is_sensitive(path):
            added += _index_file(path, coll, existing)
    else:
        return {"error": f"Percorso non trovato: {path}"}
    
    _save(data)
    return {"collection": collection, "files_indexed": added,
            "total_chunks": len(coll["chunks"])}

def _index_file(fpath: str, coll: dict, existing: set) -> int:
    try:
        with open(fpath) as f:
            text = f.read()
    except Exception:
        return 0
    added = 0
    for chunk in _chunk_text(text):
        cid = f"{fpath}:{len(coll['chunks'])}"
        if cid in existing:
            continue
        try:
            emb = _embed(chunk)
            coll["chunks"].append({
                "id": cid, "text": chunk[:2000], "source": fpath, "embedding": emb
            })
            added += 1
        except Exception:
            continue
    return added

def rag_query(question: str, collection: str = "default", k: int = 3) -> dict:
    data = _load()
    chunks = data["collections"].get(collection, {}).get("chunks", [])
    if not chunks:
        return {"error": f"Nessun chunk nella collection '{collection}'. Esegui prima rag_index."}
    
    q_emb = _embed(question)
    scored = []
    for c in chunks:
        scored.append((_cosine(q_emb, c["embedding"]), c))
    scored.sort(key=lambda x: -x[0])
    
    top = [{"score": round(s, 3), "source": c["source"], "text": c["text"][:400]}
           for s, c in scored[:k]]
    return {"question": question, "collection": collection,
            "total_chunks": len(chunks), "results": top}

# ═══ MCP HANDLER ═══
def handle(req):
    m = req.get("method", ""); p = req.get("params", {}); rid = req.get("id", 1)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "rag_index", "description": "Indicizza documenti .md/.txt in chunk con embedding locale all-minilm. Una tantum per corpus.",
             "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "collection": {"type": "string"}}, "required": ["path"]}},
            {"name": "rag_query", "description": "Ricerca semantica nei documenti indicizzati. Ritorna i chunk più rilevanti per la domanda.",
             "inputSchema": {"type": "object", "properties": {"question": {"type": "string"}, "collection": {"type": "string"}, "k": {"type": "integer"}}, "required": ["question"]}},
        ]}}
    if m == "tools/call":
        t = p.get("name", ""); a = p.get("arguments", {})
        try:
            if t == "rag_index": r = rag_index(a["path"], a.get("collection", "default"))
            elif t == "rag_query": r = rag_query(a["question"], a.get("collection", "default"), a.get("k", 3))
            else: return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"error": str(e)[:200]})}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
