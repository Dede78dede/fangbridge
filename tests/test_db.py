import sys, os, pytest
sys.path.insert(0, "src")
class TestDB:
    def test_db_connection(self):
        from fangbridge.core.db import get_connection
        conn = get_connection()
        assert conn is not None
    
    def test_db_tables_exist(self):
        from fangbridge.core.db import init_all_tables, get_connection
        init_all_tables()
        c = get_connection()
        tables = c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        assert len(tables) >= 3  # memories, cache, engram

    def test_db_wal_mode(self):
        from fangbridge.core.db import get_connection
        conn = get_connection()
        result = conn.execute("PRAGMA journal_mode").fetchone()
        assert result[0].upper() == "WAL"
