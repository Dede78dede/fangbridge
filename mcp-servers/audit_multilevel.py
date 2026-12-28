#!/usr/bin/env python3
"""Audit multi-livello: registry, memoria, cache, utilizzo reale."""
import json
import os
import sqlite3
import time
from collections import Counter

print("=== 1. REGISTRY ===")
t0 = time.time()
d = json.load(open(os.path.expanduser("~/.deepseek/data/meta_registry.json")))
ms = (time.time() - t0) * 1000
print("parse meta_registry.json: %.1f ms | %d server" % (ms, len(d)))
t0 = time.time()
d2 = json.load(open(os.path.expanduser("~/.deepseek/data/skill_registry.json")))
print("parse skill_registry.json: %.1f ms | %d skill" % ((time.time() - t0) * 1000,
      len(d2.get("skills", {}))))

print("\n=== 2. MEMORY.DB ===")
c = sqlite3.connect(os.path.expanduser("~/.deepseek/data/memory.db"))
tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
for t in tabs:
    try:
        n = c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    except Exception:
        n = "?"
    print("  memory.db %s: %s righe" % (t, n))
c.close()

print("\n=== 3. TIERED MEMORY ===")
c = sqlite3.connect(os.path.expanduser("~/.deepseek/data/tiered_memory.db"))
tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
for t in tabs:
    try:
        n = c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    except Exception:
        n = "?"
    print("  tiered %s: %s righe" % (t, n))
c.close()

print("\n=== 4. CACHE SEMANTICA ===")
d = json.load(open(os.path.expanduser("~/.deepseek/data/semantic_cache.json")))
print("  semantic_cache.json: %d entry" % len(d))
c = sqlite3.connect(os.path.expanduser("~/.deepseek/data/semantic_cache.db"))
n = c.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
print("  semantic_cache.db: %d entry" % n)
c.close()

print("\n=== 5. CHROMADB ===")
try:
    import chromadb
    cl = chromadb.PersistentClient(path=os.path.expanduser("~/.deepseek/data/chromadb"))
    cols = cl.list_collections()
    for col in cols:
        print("  collection:", col.name, "| count:", col.count())
except Exception as e:
    print("  chromadb:", str(e)[:80])

print("\n=== 6. UTILIZZO REALE MCP ===")
lines = [json.loads(l) for l in open(os.path.expanduser("~/.deepseek/logs/mcp_calls.jsonl")) if l.strip()]
print("  mcp_calls totali:", len(lines))
print("  metodi:", dict(Counter(l.get("method") for l in lines)))
print("  top server:", Counter(l.get("server", "?") for l in lines).most_common(6))

print("\n=== 7. UTILIZZO TUI (turn_usage) ===")
up = os.path.expanduser("~/.deepseek/logs/turn_usage.jsonl")
if os.path.exists(up):
    ul = [json.loads(l) for l in open(up) if l.strip()]
    turns = [l for l in ul if l.get("event") == "turn_end"]
    total_in = sum(l.get("input_tokens", 0) for l in turns)
    total_out = sum(l.get("output_tokens", 0) for l in turns)
    print("  turn_end registrati:", len(turns))
    print("  token input totali:", total_in, "| output:", total_out)
else:
    print("  turn_usage.jsonl: assente (hook telemetria non attivo o TUI non riavviato)")

print("\n=== 8. TRANSLATION CACHE ===")
d = json.load(open(os.path.expanduser("~/.deepseek/data/translation_cache.json")))
print("  entry:", len(d))
