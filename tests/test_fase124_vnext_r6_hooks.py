import json, os, sqlite3, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"hooks"))
from fangbridge.hook_runtime import (atomic_write_json, resource_snapshot,
    rotate_if_large, sqlite_ro, tail_jsonl)
from fangbridge.observability import build_report

class HookRuntime(unittest.TestCase):
 def test_atomic_tail_rotate_ro(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/"x.json"; self.assertTrue(atomic_write_json(p,{"a":1}))
   self.assertEqual(json.loads(p.read_text()),{"a":1})
   self.assertEqual(oct(p.stat().st_mode)[-3:],"600")
   log=Path(td)/"a.jsonl"
   log.write_text("\n".join(json.dumps({"i":i}) for i in range(100))+"\n")
   self.assertEqual([r["i"] for r in tail_jsonl(log,max_lines=2,max_bytes=200)],[98,99])
   self.assertTrue(rotate_if_large(log,10)); self.assertTrue((Path(td)/"a.jsonl.1").exists())
   missing=Path(td)/"no.db"
   with self.assertRaises(sqlite3.Error): sqlite_ro(missing)
   self.assertFalse(missing.exists())
 def test_resource_snapshot_no_subprocess(self):
  snap=resource_snapshot(); self.assertIn("ram_low",snap)
 def test_audit_rotation_suffix_bug_fixed(self):
  text=(ROOT/"hooks/audit_log.py").read_text()
  self.assertNotIn('with_suffix(".jsonl.1")',text.replace(
      '# with_suffix(".jsonl.1") raises ValueError: rotation never happened.',''))
  msg=(ROOT/"hooks/message_submit_hook.py").read_text()
  self.assertIn("tail_jsonl",msg); self.assertIn("sqlite_ro",msg)
  health=(ROOT/"hooks/health_refresh_hook.py").read_text()
  self.assertIn("Least-privilege env",health)
 def test_observability_bad_types_and_clamp(self):
  with tempfile.TemporaryDirectory() as td:
   cfg=Path(td)/"free-pool.toml"; cfg.write_text("")
   db=Path(td)/"ledger.sqlite3"; conn=sqlite3.connect(db)
   conn.execute("CREATE TABLE calls(ts REAL,status INT,outcome TEXT,error_kind TEXT,latency_ms TEXT,tokens_in TEXT,tokens_out TEXT,provider TEXT)")
   conn.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)",
                (9999999999,200,"ok",None,"bad","x",None,"p"))
   conn.execute("CREATE TABLE breakers(provider TEXT,open_until REAL)")
   conn.commit(); conn.close()
   report=build_report(cfg,days=9999,paths={"free_pool":db,
       "embed_shadow":Path(td)/"no1","proxy_shadow":Path(td)/"no2"},
       now=9999999999)
   self.assertEqual(report["window_days"],90)
   self.assertIsNone(report["free_pool"]["summary"]["cost_eur"])


# S4: live glue coverage. These tests keep clocks, storage, and hook policy local.
from unittest.mock import Mock, patch

import budget_hook as budget_hook
import message_submit_hook as message_hook
from fangbridge import budget_policy


class S4LiveGlueCoverage(unittest.TestCase):
    def test_budget_hook_usage_records_and_checkpoints(self):
        class Ledger:
            def __init__(self):
                self.closed = False
                self.recorded = None

            def phase_totals(self, phase):
                return {"cache_miss": 0}

            def record_cumulative(self, **kwargs):
                self.recorded = kwargs
                return {"cache_miss": 100}

            def close(self):
                self.closed = True

        ledger = Ledger()
        policy = {
            "interactive_session_cache_miss_cap": 100,
            "ledger_path": "unused-by-fake-ledger",
        }
        plan = object()
        alert = Mock()
        checkpoint = Mock()
        with (
            patch.object(budget_policy, "load_policy", return_value=policy),
            patch.object(budget_policy, "BudgetLedger", return_value=ledger),
            patch.object(budget_policy, "extract_usage", return_value={"input_tokens": 9}),
            patch.object(budget_policy, "make_plan", return_value=plan) as make_plan,
            patch.object(budget_policy, "write_alert", alert),
            patch.object(budget_policy, "write_checkpoint", checkpoint),
        ):
            self.assertIsNone(
                budget_hook.handle(
                    {"session_id": "session-a", "provider": "local", "model": "m1"}
                )
            )
        self.assertEqual(ledger.recorded["phase"], "interactive:session-a")
        self.assertEqual(ledger.recorded["provider"], "local")
        self.assertEqual(ledger.recorded["model"], "m1")
        self.assertEqual(make_plan.call_args.kwargs["cap_override"], 100)
        alert.assert_called_once_with(policy, plan, {"cache_miss": 100})
        self.assertEqual(
            [call.kwargs["outcome"] for call in checkpoint.call_args_list],
            ["budget_checkpoint_70", "budget_checkpoint_90", "budget_checkpoint_100"],
        )
        self.assertTrue(ledger.closed)

    def test_budget_hook_soft_thresholds_and_gate_reason(self):
        class Ledger:
            def __init__(self, used):
                self.used = used
                self.closed = False

            def phase_totals(self, phase):
                return {"cache_miss": self.used}

            def close(self):
                self.closed = True

        policy = {
            "interactive_session_cache_miss_cap": 100,
            "ledger_path": "unused-by-fake-ledger",
        }
        for used, expected in (
            (100, "Budget soft 100%"),
            (90, "Budget warn 90%"),
            (70, "Budget warn:"),
            (69, None),
        ):
            ledger = Ledger(used)
            with (
                patch.object(budget_policy, "load_policy", return_value=policy),
                patch.object(budget_policy, "BudgetLedger", return_value=ledger),
                patch.object(budget_policy, "extract_usage", return_value=None),
                patch.object(budget_policy, "cost_time_gate", return_value={"reasons": []}),
            ):
                result = budget_hook.handle({"text": "continue"}, now=123)
            if expected is None:
                self.assertIsNone(result)
            else:
                self.assertIn(expected, result["text"])
            self.assertTrue(ledger.closed)

        ledger = Ledger(69)
        with (
            patch.object(budget_policy, "load_policy", return_value=policy),
            patch.object(budget_policy, "BudgetLedger", return_value=ledger),
            patch.object(budget_policy, "extract_usage", return_value=None),
            patch.object(
                budget_policy,
                "cost_time_gate",
                return_value={"reasons": ["test gate reason"]},
            ),
        ):
            result = budget_hook.handle({"text": "continue"}, now=123)
        self.assertIn("test gate reason", result["text"])
        self.assertTrue(ledger.closed)

    def test_message_hook_load_rules_filters_and_caps(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "memory.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE rules(priority TEXT, category TEXT, rule TEXT, enabled INTEGER)"
            )
            conn.executemany(
                "INSERT INTO rules VALUES(?,?,?,?)",
                [
                    ("P0", "system", "always keep", 1),
                    ("P1", "code", "matching intent", 1),
                    ("P1", "web", "other intent", 1),
                    ("P2", "code", "lower priority", 1),
                    ("P0", "code", "disabled", 0),
                ],
            )
            conn.commit()
            conn.close()
            with patch.object(message_hook, "MEMORY_DB", str(db)):
                self.assertEqual(
                    message_hook.load_rules(["code"]),
                    [
                        {"priority": "P0", "category": "system", "rule": "always keep"},
                        {"priority": "P1", "category": "code", "rule": "matching intent"},
                    ],
                )
            with patch.object(message_hook, "MEMORY_DB", str(Path(td) / "missing.db")):
                self.assertEqual(message_hook.load_rules(["code"]), [])

    def test_message_hook_memory_fallback_excludes_deleted_rows(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "memory.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE memories(id INTEGER PRIMARY KEY, content TEXT, deleted INTEGER)"
            )
            conn.executemany(
                "INSERT INTO memories(content, deleted) VALUES(?,?)",
                [("python code memory", 0), ("python deleted secret", 1)],
            )
            conn.commit()
            conn.close()
            with patch.object(message_hook, "MEMORY_DB", str(db)):
                result = message_hook.search_memory("python", ["code"])
                self.assertTrue(result)
                self.assertIn(
                    "python", message_hook._intent_memory_query("", ["codice"])
                )
                self.assertTrue(all("deleted secret" not in item for item in result))
                self.assertEqual(message_hook.search_memory("python", ["code"]), result)
            with patch.object(message_hook, "MEMORY_DB", str(Path(td) / "missing.db")):
                self.assertEqual(message_hook.search_memory("python", ["code"]), [])

    def test_message_hook_local_files_and_fixed_clock(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            health = root / "health.json"
            health.write_text(
                json.dumps(
                    {
                        "servers": {
                            "one": {"consecutive_failures": 3, "last_time": 999},
                            "few": {"consecutive_failures": 2, "last_time": 999},
                            "old": {"consecutive_failures": 5, "last_time": -10000},
                            "two": {"consecutive_failures": 3, "last_time": 998},
                            "three": {"consecutive_failures": 3, "last_time": 997},
                            "four": {"consecutive_failures": 3, "last_time": 996},
                        }
                    }
                )
            )
            canonical = root / "canonical.jsonl"
            legacy = root / "legacy.jsonl"
            canonical.write_text('{"server":"canonical"}\n')
            legacy.write_text('{"server":"legacy"}\n')
            with (
                patch.object(message_hook, "HEALTH", str(health)),
                patch.object(message_hook, "ERRORS_LOG", str(canonical)),
                patch.object(message_hook, "ERRORS", str(legacy)),
                patch.object(message_hook.time, "time", return_value=1000),
            ):
                self.assertEqual(message_hook.health_failing(), ["one", "two", "three"])
                self.assertEqual(message_hook.recent_errors(), [{"server": "canonical"}])
            with (
                patch.object(message_hook, "ERRORS_LOG", str(root / "missing.jsonl")),
                patch.object(message_hook, "ERRORS", str(legacy)),
            ):
                self.assertEqual(message_hook.recent_errors(), [{"server": "legacy"}])
            with patch.object(message_hook, "HEALTH", str(root / "invalid.json")):
                self.assertEqual(message_hook.health_failing(), [])

    def test_message_hook_translation_and_route_output(self):
        with tempfile.TemporaryDirectory() as td:
            route_path = Path(td) / "route.json"
            with (
                patch.object(message_hook, "_IT_EN", {"cat": "gatto"}),
                patch.object(message_hook, "ROUTE_OUT", str(route_path)),
                patch.object(message_hook.time, "time", return_value=123.0),
            ):
                self.assertEqual(
                    message_hook.translate("Catalogo cat"),
                    {"original": "Catalogo cat", "translated": "catalogo gatto"},
                )
                self.assertEqual(message_hook.translate("x" * 401), {})
                message_hook.write_route(["code"])
                saved = json.loads(route_path.read_text())
                self.assertEqual(saved["ts"], 123.0)
                self.assertEqual(saved["intents"], ["code"])
                before = route_path.read_text()
                message_hook.write_route([])
                self.assertEqual(route_path.read_text(), before)

    def test_message_hook_skill_and_rag_slices(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            registry = root / "skills.json"
            output = root / "skill-slice.json"
            route = root / "rag.json"
            keyword = message_hook.INTENT_CATEGORIES["code"]["kw"][0]
            registry.write_text(
                json.dumps(
                    {"skills": {"coding": {"triggers": [keyword], "description": ""}}}
                )
            )
            with (
                patch.object(message_hook, "SKILL_REG", str(registry)),
                patch.object(message_hook, "SKILL_OUT", str(output)),
                patch.object(message_hook, "RAG_PRELOAD", str(route)),
                patch.object(message_hook.time, "time", return_value=1000.0),
            ):
                message_hook.write_skill_slice(["code"])
                skill = json.loads(output.read_text())
                self.assertEqual(skill["skills"], [{"name": "coding"}])
                message_hook.write_skill_slice([])
                self.assertEqual(message_hook.rag_preload(["code"]), [])
                route.write_text(
                    json.dumps(
                        {
                            "ts": 990,
                            "intents": ["code"],
                            "results": [
                                {"source": "a", "text": "first"},
                                {"source": "b", "text": "second"},
                                {"source": "c", "text": "third"},
                            ],
                        }
                    )
                )
                self.assertEqual(
                    message_hook.rag_preload(["code"], max_results=2),
                    ["- a: first", "- b: second"],
                )
                self.assertEqual(message_hook.rag_preload(["web"]), [])
                route.write_text(json.dumps({"ts": 0, "intents": ["code"]}))
                self.assertEqual(message_hook.rag_preload(["code"]), [])

    def test_message_hook_render_composes_only_present_sections(self):
        block = message_hook.render_block(
            ["code"],
            [{"priority": "P0", "rule": "keep this"}],
            ["related memory"],
            {"original": "ciao", "translated": "hello"},
            ["server-a", "server-b", "server-c"],
            [{"server": "db", "category": "timeout", "suggested_fix": "inspect logs"}],
            ["- doc: result"],
        )
        self.assertIn("intent code", block)
        self.assertIn("P0:keep this", block)
        self.assertIn("related memory", block)
        self.assertIn("ciao -> hello", block)
        self.assertIn("server-a, server-b", block)
        self.assertIn("fix: inspect logs", block)
        self.assertIn("RAG preload", block)
        self.assertEqual(message_hook.render_block([], [], [], {}, [], []), "")


if __name__ == "__main__":
    unittest.main()
