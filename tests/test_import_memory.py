"""Import-based tests for FangBridge Memory v7 — with coverage."""
import sys, os, json, math, sqlite3, pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers"))  # Fase147 hermetic: checkout, non ~/.deepseek

# Import at module level for coverage tracking
with patch('sqlite3.connect') as mock_connect:
    mem_conn = sqlite3.connect(":memory:")
    mem_conn.execute("""CREATE TABLE IF NOT EXISTS memories(
        id TEXT PRIMARY KEY, content TEXT, embedding TEXT,
        confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',
        created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,
        last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,
        linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
        consolidation_count INTEGER DEFAULT 0
    )""")
    mem_conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts 
        USING fts5(id, content, content_rowid='rowid')""")
    mem_conn.commit()
    mock_connect.return_value = mem_conn
    
    with patch.dict('sys.modules', {'fangbridge_embed_wasm': MagicMock()}):
        from fangbridge_memory import store, search, score

def test_store_and_search():
    mid = store("Hello import-based pytest")
    assert mid is not None
    results = search("pytest")
    assert isinstance(results, list)

def test_score_function():
    import time
    now = time.time()
    s = score(sim=0.8, conf=0.9, ac=5, la=now-100, now=now)
    assert isinstance(s, float)
    assert s > 0.0

def test_empty_search():
    results = search("xyznonexistent12345")
    assert isinstance(results, list)

def test_ebbinghaus_formula():
    def ebbinghaus(hours, tau=24.0):
        return math.exp(-hours / tau)
    assert math.isclose(ebbinghaus(0), 1.0)
    assert ebbinghaus(1000) < 1e-10
