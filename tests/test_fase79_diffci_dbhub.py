"""Fase79: guard DiffCI blocked/allowlist + DBHub snapshot/proxy."""
import io
import json
import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.diffci_dbhub import (dbhub_command, dbhub_config,
                                     diffci_command, filter_tools,
                                     make_snapshot, proxy_dbhub,
                                     run_diffci)
from fangbridge.security_cli import GuardError


def fake_bin(directory: Path, body: str) -> Path:
    path = directory / "fake-tool"
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class TestDiffCI(unittest.TestCase):
    def test_allowlist_e_env_telemetria_off(self):
        cmd, env = diffci_command("observe", ROOT)
        self.assertIn("--no-send", cmd)
        self.assertEqual(env["DO_NOT_TRACK"], "1")
        self.assertEqual(env["DIFFCI_NO_SEND"], "1")
        cmd, _ = diffci_command("select", ROOT, base="HEAD~1")
        self.assertEqual(cmd[1], "plan")
        cmd, _ = diffci_command("explain", ROOT, test="tests/x.py")
        self.assertEqual(cmd[1], "explain")
        for bad in ("init", "check", "verify", "mcp", "run", "hook"):
            with self.assertRaises(GuardError):
                diffci_command(bad, ROOT)

    def test_disabilitato_di_default(self):
        os.environ.pop("FANG_DIFFCI_ENABLE", None)
        cmd, env = diffci_command("observe", ROOT)
        result = run_diffci(cmd, env, 10)
        self.assertEqual(result["status"], "blocked_not_enabled")
        self.assertEqual(result["exit_code"], 3)


class TestDBHub(unittest.TestCase):
    def _db(self, tmp: str) -> Path:
        path = Path(tmp) / "src.db"
        con = sqlite3.connect(str(path))
        con.execute("CREATE TABLE t (id INTEGER, v TEXT)")
        con.executemany("INSERT INTO t VALUES (?,?)",
                        [(i, f"v{i}") for i in range(5)])
        con.commit()
        con.close()
        return path

    def test_snapshot_0444_e_config_ro(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = make_snapshot(self._db(tmp), Path(tmp) / "snap")
            self.assertEqual(oct(snap.stat().st_mode)[-3:], "444")
            config = dbhub_config(snap, 50)
            self.assertIn("mode=ro", config)
            self.assertIn("readonly = true", config)
            self.assertIn("max_rows = 50", config)
            self.assertIn("fang_tables", config)
            cmd, _ = dbhub_command(Path(tmp) / "dbhub.toml")
            self.assertIn("stdio", cmd)
            self.assertNotIn("http", cmd)
            snap.chmod(0o644)

    def test_filter_tools_allowlist(self):
        msg = {"result": {"tools": [
            {"name": "execute_sql_snapshot"},
            {"name": "search_objects_snapshot"},
            {"name": "fang_tables_snapshot"},
            {"name": "health_check_snapshot"},
            {"name": "explain_sql_snapshot"}]}}
        names = [t["name"] for t in filter_tools(msg)["result"]["tools"]]
        self.assertEqual(len(names), 3)

    def test_proxy_rifiuta_tool_fuori_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Fake MCP: risponde a ogni riga con result vuoto.
            fake = fake_bin(Path(tmp),
                            "while IFS= read -r line; do "
                            "echo '{\"jsonrpc\":\"2.0\",\"id\":1,"
                            "\"result\":{}}'; done\n")
            out = io.StringIO()
            req = json.dumps({"jsonrpc": "2.0", "id": 9,
                              "method": "tools/call",
                              "params": {"name": "health_check"}})
            code = proxy_dbhub([str(fake)], {"HOME": tmp}, 5,
                               stdin=io.StringIO(req + "\n"),
                               stdout=out)
            self.assertEqual(code, 0)
            self.assertIn("allowlist", out.getvalue())


if __name__ == "__main__":
    unittest.main()
