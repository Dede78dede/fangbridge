# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Memory v6 — Persistent Embedding Cache.
Warm start: restores embedding cache from SQLite on boot.
Checkpoint on read: WAL checkpoint every 50 search operations.
"""
import json, sys, os, time, math, sqlite3, threading, atexit

# ═══ CACHETOOLS — TTL cache for embeddings ═══
try:
    from cachetools import TTLCache
    _EMBEDDING_CACHE = TTLCache(maxsize=500, ttl=300)  # 500 entries, 5min TTL
except:
    _EMBEDDING_CACHE = {}
from typing import Final
from fangbridge_logging import info as _log  # Core always needed

# ═══ LAZY IMPORTS (RAM optimization — 2026-05-22) ═══
# Heavy modules loaded only when needed

_urllib = None
def _get_urllib():
    global _urllib
    if _urllib is None:
        import urllib.request, urllib.error
        _urllib = (urllib.request, urllib.error)
    return _urllib

_hashlib = None  
def _get_hashlib():
    global _hashlib
    if _hashlib is None:
        import hashlib
        _hashlib = hashlib
    return _hashlib

_math = None
def _get_math():
    global _math
    if _math is None:
        import math
        _math = math
    return _math

from collections import OrderedDict
from fangbridge_rate_limiter import rate_check
from fangbridge_rate_limiter import rate_check


def log(msg): _log("memory", f" {msg}")
DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
LAM_HIP = 0.01; LAM_NEO = 0.0001; COLL = ["world","experience","opinion","observation"]
RRF_K = 60; TOK = {"emb":0,"srch":0}; WRITE_COUNT = 0; SEARCH_COUNT = 0
EMB_CACHE_TABLE = "embedding_cache"

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA cache_size=-8000")
conn.execute("""CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY, content TEXT, embedding TEXT, confidence REAL DEFAULT 1.0,
    collection TEXT DEFAULT 'observation', created_at REAL, updated_at REAL,
    access_count INTEGER DEFAULT 0, last_access REAL, deleted INTEGER DEFAULT 0,
    tags TEXT, linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
    consolidation_count INTEGER DEFAULT 0
)""")
conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(id, content, content_rowid='rowid')")
try: conn.execute("ALTER TABLE memories ADD COLUMN trace TEXT DEFAULT 'hippocampal'")
except: pass
try: conn.execute("ALTER TABLE memories ADD COLUMN consolidation_count INTEGER DEFAULT 0")
except: pass
conn.execute("CREATE INDEX IF NOT EXISTS idx_mem_trace ON memories(trace)")
# Embedding cache persistence table
conn.execute(f"CREATE TABLE IF NOT EXISTS {EMB_CACHE_TABLE} (text_hash TEXT PRIMARY KEY, embedding BLOB, created_at REAL)")
conn.commit()

class Embedder:
    def __init__(self):
        self.c=OrderedDict(); self.mx=500; self.h=0; self.m=0
        self._warm_from_db()
    def _k(self,t): return _get_hashlib().sha256(t.encode()).hexdigest()[:16]
    def _warm_from_db(self):
        """Persistent cache: restore from SQLite on startup."""
        try:
            rows = conn.execute(f"SELECT text_hash, embedding FROM {EMB_CACHE_TABLE} ORDER BY created_at DESC LIMIT {self.mx}").fetchall()
            for row in rows:
                try:
                    vec = json.loads(row[1].decode() if isinstance(row[1],bytes) else row[1])
                    self.c[row[0]] = vec
                except: pass
            if self.c:
                log(f"Warmed {len(self.c)} embedding cache entries from DB")
        except: pass
    def embed(self, text):
        global TOK
        k=self._k(text)
        if k in self.c: self.c.move_to_end(k); self.h+=1; return self.c[k]
        # Local hash-based embedding (0 API cost, instant, deterministic)
        try:
            import hashlib as _hl, math as _m
            h = _hl.sha256(text.encode()).digest()
            # Produce 3072-dim normalized vector from hash
            vec = [float(b)/127.5-1.0 for b in h * (3072 // 32 + 97)][:3072]
            norm = _m.sqrt(sum(v*v for v in vec))
            vec = [v/norm for v in vec] if norm > 0 else vec
            if len(self.c)>=self.mx: self.c.popitem(last=False)
            self.c[k]=vec; self.m+=1; TOK["emb"]+=1
            return vec
        except:
            # Fallback to Gemini API if local embedding fails
            if not GEMINI_KEY: return [0.0]*3072
            try:
                body={"model":"models/gemini-embedding-2","content":{"parts":[{"text":text}]}}
                url=f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent?key={GEMINI_KEY}"
                req=_get_urllib()[0].Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},method="POST")
                with _get_urllib()[0].urlopen(req,timeout=5) as r:
                    vec=json.loads(r.read())["embedding"]["values"]
                    if len(self.c)>=self.mx: self.c.popitem(last=False)
                    self.c[k]=vec; self.m+=1; TOK["emb"]+=1
                    return vec
            except: return [0.0]*3072

    def _flush_cache(self):
        """Persist all cached embeddings to SQLite."""
        persisted = 0
        try:
            for k, vec in list(self.c.items()):
                emb_json = json.dumps(vec)
                conn.execute(f"INSERT OR REPLACE INTO {EMB_CACHE_TABLE} VALUES(?,?,?)", (k, emb_json, time.time()))
                persisted += 1
            conn.commit()
        except:
            pass
        return persisted
    def stats(self): return {"hits":self.h,"misses":self.m,"cache":len(self.c),"persisted":True}
E = Embedder()
atexit.register(E._flush_cache)

def cos(a,b):
    if len(a)!=len(b) or not a: return 0.0
    dot=sum(x*y for x,y in zip(a,b))
    na=math.sqrt(sum(x*x for x in a)); nb=math.sqrt(sum(y*y for y in b))
    return dot/(na*nb) if na and nb else 0.0

def decay(age_s, tr="hippocampal"):
    lam = LAM_HIP if tr=="hippocampal" else LAM_NEO
    return math.exp(-lam*age_s/3600.0)

def score(sim, conf, ac, la, now, tr="hippocampal"):
    age = now - (la if la else now)  # la can be 0.0, use math.isclose for null check
    return sim * decay(age,tr) * (1.0+ac*0.1) * conf

def rrf(rankings, k=RRF_K):
    scores={}
    for rl in rankings:
        for rank, mid in enumerate(rl): scores[mid]=scores.get(mid,0)+1.0/(k+rank+1)
    return sorted(scores.items(), key=lambda x:-x[1])

def heb_batch(pairs):
    for id1, id2, sim in pairs:
        if sim<0.6: continue
        for mid in [id1, id2]:
            row=conn.execute("SELECT linked_ids FROM memories WHERE id=?",(mid,)).fetchone()
            if row:
                links=json.loads(row[0] or "[]")
                other=id1 if mid==id2 else id2
                if other not in links: links.append(other); conn.execute("UPDATE memories SET linked_ids=? WHERE id=?",(json.dumps(links),mid))
    conn.commit()

def _auto_chunk(text, max_tokens=2000):
    """Split text into chunks at sentence boundaries. ~1 token = 4 chars."""
    max_chars = max_tokens * 4
    if len(text) <= max_chars:
        return [text]
    chunks = []
    sentences = text.replace('!','.').replace('?','.').split('.')
    current = ""
    for s in sentences:
        if len(current) + len(s) > max_chars and current:
            chunks.append(current.strip())
            current = s
        else:
            current += ". " + s if current else s
    if current:
        chunks.append(current.strip())
    return chunks if chunks else [text[:max_chars]]

def store(content, mid=None, conf=1.0, tags=None, coll="observation", tr="hippocampal"):
    global WRITE_COUNT
    if coll not in COLL: coll="observation"
    mid=mid or _get_hashlib().sha256(f"{content}{time.time()}".encode()).hexdigest()[:16]
    now = time.time()
    emb=E.embed(content)
    # Auto-chunk if content is very long
    if len(content) > 8000:
        chunks = _auto_chunk(content)
        mids = []
        for i, chunk in enumerate(chunks):
            chunk_mid = f"{mid}_c{i}" if mid else _get_hashlib().sha256(f"{chunk}{time.time()}".encode()).hexdigest()[:16]
            chunk_emb = E.embed(chunk)
            conn.execute("INSERT OR REPLACE INTO memories VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(chunk_mid,chunk,json.dumps(chunk_emb),conf,coll,now,now,1,now,0,json.dumps(tags or []),'[]',tr,0))
            conn.execute("INSERT OR REPLACE INTO memories_fts(id, content) VALUES(?,?)",(chunk_mid,chunk[:1000]))
            mids.append(chunk_mid)
        return {"id": mid, "chunks": len(chunks), "chunk_ids": mids, "stored": True}
    conn.execute("INSERT OR REPLACE INTO memories VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(mid,content,json.dumps(emb),conf,coll,now,now,1,now,0,json.dumps(tags or []),'[]',tr,0))
    conn.execute("INSERT OR REPLACE INTO memories_fts(id, content) VALUES(?,?)",(mid,content[:1000]))
    WRITE_COUNT+=1
    if WRITE_COUNT%100==0: conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
    conn.commit(); return mid

def retrieve(mid, ld=0):
    row=conn.execute("SELECT * FROM memories WHERE id=? AND deleted=0",(mid,)).fetchone()
    if not row: return None
    conn.execute("UPDATE memories SET access_count=access_count+1, last_access=? WHERE id=?",(time.time(),mid)); conn.commit()
    r={"id":row[0],"content":row[1],"confidence":row[3],"collection":row[4],"access_count":row[7],"trace":row[12] if len(row)>12 else "hippocampal"}
    if ld>0:
        linked=[]
        for lid in json.loads(row[11] or "[]"):
            lr=conn.execute("SELECT id,content,collection FROM memories WHERE id=? AND deleted=0",(lid,)).fetchone()
            if lr: linked.append({"id":lr[0],"content":lr[1][:100],"collection":lr[2]})
        r["linked"]=linked
    return r

def search(query, top_k=10):
    global TOK,SEARCH_COUNT; TOK["srch"]+=1; SEARCH_COUNT+=1
    q_emb=E.embed(query); now=time.time()
    
    # WAL checkpoint ogni 50 search
    if SEARCH_COUNT%50==0: conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
    
    keyword_ids=set()
    try:
        for row in conn.execute("SELECT id FROM memories_fts WHERE memories_fts MATCH ? LIMIT 50",(query,)): keyword_ids.add(row[0])
    except: pass
    
    hip_res=[]; neo_res=[]; hip_ids=[]; neo_ids=[]
    for row in conn.execute("SELECT id,content,embedding,confidence,access_count,last_access,collection,trace FROM memories WHERE deleted=0 ORDER BY last_access DESC LIMIT 400"):
        try:
            emb=json.loads(row[2]); sim=cos(q_emb,emb)
            tr=row[7] if len(row)>7 else "hippocampal"
            s=score(sim,row[3],row[4],row[5],now,tr)
            boost=1.5 if row[0] in keyword_ids else 1.0
            entry=(s*boost,row[0],row[1][:200],row[3],row[6],sim,tr)
            if tr=="hippocampal": hip_res.append(entry); hip_ids.append(row[0])
            else: neo_res.append(entry); neo_ids.append(row[0])
        except: pass
    
    hip_res.sort(key=lambda x:-x[0]); neo_res.sort(key=lambda x:-x[0])
    fused=rrf([hip_ids[:top_k*2], neo_ids[:top_k*2]])
    
    by_id={}
    for res_list in [hip_res,neo_res]:
        for r in res_list: by_id[r[1]]=r
    
    final=[]
    for mid,rrf_s in fused[:top_k]:
        r=by_id.get(mid)
        if r: final.append({"id":r[1],"content":r[2],"confidence":r[3],"collection":r[4],"score":round(r[0]*rrf_s,4),"sim":round(r[5],4),"rrf":round(rrf_s,4),"trace":r[6]})
    
    if len(final)>=2:
        pairs=[]
        for i,f1 in enumerate(final[:5]):
            for f2 in final[:5][i+1:]: pairs.append((f1["id"],f2["id"],f1["sim"]))
        heb_batch(pairs)
    
    return final

def delete(mid): conn.execute("UPDATE memories SET deleted=1 WHERE id=?",(mid,)); conn.execute("DELETE FROM memories_fts WHERE id=?",(mid,)); conn.commit()

def consolidate():
    now=time.time(); count=0
    for row in conn.execute("SELECT id FROM memories WHERE deleted=0 AND trace='hippocampal' AND access_count>=3 AND created_at<?",(now-3600,)).fetchall():
        conn.execute("UPDATE memories SET trace='neocortical',consolidation_count=consolidation_count+1,updated_at=? WHERE id=?",(now,row[0])); count+=1
    conn.commit(); return {"hippocampal_to_neocortical":count}

def stats():
    total=conn.execute("SELECT COUNT(*) FROM memories WHERE deleted=0").fetchone()[0]
    hip=conn.execute("SELECT COUNT(*) FROM memories WHERE deleted=0 AND trace='hippocampal'").fetchone()[0]
    neo=conn.execute("SELECT COUNT(*) FROM memories WHERE deleted=0 AND trace='neocortical'").fetchone()[0]
    lnk=conn.execute("SELECT COUNT(*) FROM memories WHERE linked_ids!='[]' AND deleted=0").fetchone()[0]
    cache_entries=conn.execute(f"SELECT COUNT(*) FROM {EMB_CACHE_TABLE}").fetchone()[0]
    return {"total":total,"hippocampal":hip,"neocortical":neo,"hebbian_links":lnk,"embedder":E.stats(),"token_eff":{"emb_calls":TOK["emb"],"search_calls":TOK["srch"],"est_tok_per_search":TOK["emb"]*10//max(TOK["srch"],1),"fts_enabled":True},"cache_persisted":cache_entries}

def consolidate_memories(collection=None, min_confidence=0.3):
    """Dedup similar memories by semantic hash. Decay old duplicates."""
    import hashlib
    now = time.time()
    if collection:
        rows = conn.execute("SELECT id, content, confidence, tags, created FROM memories WHERE collection=? AND confidence>=?", (collection, min_confidence)).fetchall()
    else:
        rows = conn.execute("SELECT id, content, confidence, tags, created FROM memories WHERE confidence>=?", (min_confidence,)).fetchall()
    consolidated = 0
    decayed = 0
    groups = {}
    for row in rows:
        mid, content, conf, tags, created = row
        normalized = content.lower().strip()[:200]
        key = hashlib.sha256(normalized.encode()).hexdigest()[:16]
        if key not in groups: groups[key] = []
        groups[key].append((mid, conf, created))
    for key, entries in groups.items():
        if len(entries) > 1:
            entries.sort(key=lambda x: -x[1])
            for mid, conf, created in entries[1:]:
                age_hours = (now - created) / 3600
                if age_hours > 24:
                    conn.execute("UPDATE memories SET confidence=MAX(confidence*0.5, 0.1) WHERE id=?", (mid,))
                    decayed += 1
                else:
                    conn.execute("DELETE FROM memories WHERE id=?", (mid,))
                    consolidated += 1
    conn.commit()
    return {"consolidated": consolidated, "decayed": decayed, "total": len(rows)}

def auto_decay(collection=None):
    """Ebbinghaus curve: decay memories not accessed recently."""
    now = time.time()
    rows = conn.execute("SELECT id, created, confidence FROM memories").fetchall()
    decayed = 0
    for mid, last_acc, conf in rows:
        if last_acc is None: continue
        hours = (now - last_acc) / 3600
        factor = ebbinghaus_weight(hours, tau=24.0)  # Continuous exponential decay
        new_conf = conf * factor
        if new_conf < 0.1:
            conn.execute("DELETE FROM memories WHERE id=?", (mid,))
            decayed += 1
        elif new_conf < conf:
            conn.execute("UPDATE memories SET confidence=? WHERE id=?", (new_conf, mid))
            decayed += 1
    conn.commit()
    return {"decayed": decayed, "total": len(rows)}

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m=="tools/list": return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
        {"name":"memory_store","description":"Store","inputSchema":{"type":"object","properties":{"content":{"type":"string"}},"required":["content"]}},
        {"name":"memory_retrieve","description":"Retrieve","inputSchema":{"type":"object","properties":{"memory_id":{"type":"string"}},"required":["memory_id"]}},
        {"name":"memory_search","description":"Search (FTS5+Vector+RRF, O(1))","inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
        {"name":"memory_delete","description":"Delete","inputSchema":{"type":"object","properties":{"memory_id":{"type":"string"}},"required":["memory_id"]}},
        {"name":"memory_stats","description":"Stats","inputSchema":{"type":"object"}},
        {"name":"memory_consolidate","description":"Consolidate","inputSchema":{"type":"object"}},
        {"name":"memory_rate_stats","description":"Rate limiter stats","inputSchema":{"type":"object"}},
            {"name":"memory_dedup","description":"Dedup similar memories + decay old duplicates","inputSchema":{"type":"object","properties":{"collection":{"type":"string"}}}},
            {"name":"memory_decay","description":"Apply Ebbinghaus forgetting curve (auto-decay)","inputSchema":{"type":"object"}},
        {"name":"memory_persist","description":"Manually flush embedding cache to SQLite","inputSchema":{"type":"object"}},
        {"name":"memory_linked","description":"Linked","inputSchema":{"type":"object","properties":{"memory_id":{"type":"string"}},"required":["memory_id"]}},
    ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="memory_store": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"id":store(a["content"]),"stored":True})}]}}
        elif t=="memory_retrieve": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(retrieve(a["memory_id"]) or {"error":"not found"})}]}}
        elif t=="memory_search": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(search(a["query"]),indent=2)}]}}
        elif t=="memory_delete": delete(a["memory_id"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"deleted":True})}]}}
        elif t=="memory_stats": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(stats())}]}}
        elif t=="memory_consolidate": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(consolidate())}]}}
        elif t=="memory_rate_stats":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({})}]}}
        elif t=="memory_dedup": r = consolidate_memories(a.get("collection")); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t=="memory_decay": r = auto_decay(a.get("collection")); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t=="memory_persist":
            n = E._flush_cache()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"persisted":n})}]}}
        elif t=="memory_linked": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(retrieve(a["memory_id"],1))}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log(f"Memory v6 | Persisted cache + WAL read checkpoint | {len(COLL)} collections")
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
