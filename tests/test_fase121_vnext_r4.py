import asyncio
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fangbridge.core.memory import MemoryStore
from fangbridge.memory_storage import audit_storage, migrate_memory_db


def legacy_db(path: Path, rows):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE memories(id TEXT PRIMARY KEY, content TEXT, embedding TEXT,"
        "confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',"
        "created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,"
        "last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,"
        "linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',"
        "consolidation_count INTEGER DEFAULT 0)")
    conn.executemany(
        "INSERT INTO memories(id,content,confidence,collection,created_at,"
        "updated_at,access_count,last_access,deleted) VALUES(?,?,?,?,?,?,?,?,?)",
        rows)
    conn.commit()
    conn.close()


class TestVNextR4(unittest.TestCase):
    def test_migration_backup_future_and_audit_no_content(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            data = home / ".deepseek/data"
            data.mkdir(parents=True)
            now = time.time()
            legacy_db(data / "memory.db", [
                ("a", "synthetic alpha", 0.9, "observation", now, now, 1, now, 0)])
            legacy_db(data / "fangbridge.db", [
                ("b", "synthetic alpha", 0.9, "observation", now, now, 1, now, 0)])
            dry = migrate_memory_db(data / "memory.db", dry_run=True)
            self.assertFalse(dry["applied"])
            self.assertIn("content_hash", dry["missing_columns"])
            applied = migrate_memory_db(data / "memory.db", dry_run=False)
            self.assertTrue(applied["applied"])
            self.assertTrue(Path(applied["backup"]).is_file())
            self.assertEqual(oct(Path(applied["backup"]).stat().st_mode)[-3:], "600")
            conn = sqlite3.connect(data / "memory.db")
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertTrue(conn.execute(
                "SELECT content_hash FROM memories WHERE id='a'").fetchone()[0])
            conn.execute("PRAGMA user_version=99")
            conn.commit(); conn.close()
            with self.assertRaises(ValueError):
                migrate_memory_db(data / "memory.db", dry_run=True)
            audit = audit_storage(home)
            self.assertEqual(audit["overlap_memory_fangbridge"]["content_hash_overlap"], 1)
            self.assertNotIn("synthetic alpha", json.dumps(audit))

    def test_stats_decay_restore_dedup_conflict_budget(self):
        with tempfile.TemporaryDirectory() as td:
            store = MemoryStore(str(Path(td) / "memory.db"))
            first = asyncio.run(store.store(
                "alpha decision one", confidence=0.9, topic_key="topic"))
            duplicate = asyncio.run(store.store(
                "alpha decision one", confidence=0.8, topic_key="topic"))
            self.assertEqual(first, duplicate)
            asyncio.run(store.store(
                "alpha decision two", confidence=0.9, topic_key="topic"))
            results = asyncio.run(store.search("alpha", budget_tokens=20))
            self.assertTrue(results)
            self.assertLessEqual(sum(r["estimated_tokens"] for r in results), 20)
            self.assertTrue(any(r["conflict"] for r in results))
            stats = asyncio.run(store.stats())
            self.assertEqual(stats["total"], 2)
            self.assertEqual(stats["owner"], "legacy-episodic-memory")
            old = asyncio.run(store.store("old low", confidence=0.1))
            store.conn.execute(
                "UPDATE memories SET created_at=?,access_count=0 WHERE id=?",
                (time.time() - 999999, old))
            store.conn.commit()
            dry = asyncio.run(store.decay(tau=1.0))
            self.assertEqual(dry["candidates"], 1)
            self.assertEqual(dry["decayed"], 0)
            self.assertEqual(asyncio.run(store.stats())["deleted"], 0)
            applied = asyncio.run(store.decay(
                tau=1.0, dry_run=False, apply=True, reason="test-retention"))
            self.assertEqual(applied["decayed"], 1)
            self.assertFalse(applied["physical_delete"])
            self.assertEqual(asyncio.run(store.stats())["deleted"], 1)
            self.assertEqual(asyncio.run(store.restore([old]))["restored"], 1)
            self.assertEqual(asyncio.run(store.stats())["deleted"], 0)

    def test_legacy_mcp_decay_dedup_dry_run_no_physical_delete(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            data = home / ".deepseek/data"
            data.mkdir(parents=True)
            now = time.time()
            legacy_db(data / "memory.db", [
                ("a", "duplicate synthetic", 0.9, "observation", now, now, 0, now, 0),
                ("b", "duplicate synthetic", 0.8, "observation", now, now, 0, now, 0),
                ("old", "old synthetic", 0.1, "observation", now - 999999,
                 now - 999999, 0, now - 999999, 0),
            ])
            env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(ROOT / "mcp-servers")}
            requests = "\n".join(json.dumps({
                "jsonrpc": "2.0", "id": i, "method": "tools/call",
                "params": {"name": name, "arguments": args},
            }) for i, (name, args) in enumerate([
                ("memory_decay", {}),
                ("memory_dedup", {}),
                ("memory_decay", {"dry_run": False, "apply": True,
                                  "reason": "test-retention"}),
            ], 1)) + "\n"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "mcp-servers/fangbridge_memory.py")],
                input=requests, capture_output=True, text=True, timeout=30,
                cwd=ROOT / "mcp-servers", env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1000:])
            conn = sqlite3.connect(data / "memory.db")
            rows = conn.execute(
                "SELECT id,deleted FROM memories ORDER BY id").fetchall()
            conn.close()
            self.assertEqual(len(rows), 3)  # soft archive only, no DELETE
            self.assertIn(("old", 1), rows)


if __name__ == "__main__":
    unittest.main()
