import json, os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "hooks")); sys.path.insert(0, str(ROOT / "mcp-servers"))
from fangbridge.discoverability import audit, briefing, route, search
from fangbridge.budget_policy import load_policy, make_plan
import budget_hook
import fangbridge_engram_bridge as engram

class Fase82(unittest.TestCase):
    def test_catalog_audit_and_gates(self):
        r = audit(ROOT); self.assertEqual(r["findings"], []); self.assertGreaterEqual(r["entries"], 40)
        hits = search("paper arxiv ricerca", data_class="public")
        self.assertLessEqual(len(hits), 3); self.assertEqual(hits[0]["id"], "arxiv-subset")
        self.assertFalse(any(h["state"] in ("blocked", "excluded") for h in search("serena lsp codice")))
        self.assertTrue(any(h["id"] == "serena-readonly" for h in search("serena lsp", include_blocked=True, allow_heavy=True)))
        self.assertFalse(any(h["id"] == "playwright-public" for h in search("playwright browser")))
        self.assertTrue(any(h["id"] == "playwright-public" for h in search("playwright browser", data_class="public", allow_heavy=True)))
    def test_data_class_routing(self):
        self.assertEqual(route("ricerca", data_class="public")["advice"]["model"], "free")
        self.assertEqual(route("x", data_class="secret")["advice"]["model"], "deepseek-v4-pro")
        self.assertFalse(any(h["cost"] == "free" for h in search("web search", data_class="secret", allow_heavy=True)))
        p = make_plan(load_policy(ROOT/"config/budget-policy.toml"), phase="f82", prompt="x", task_class="explore", data_class="public")
        self.assertEqual(p.model, "openrouter/free")
    def test_briefing_core_compact_no_stale(self):
        self.assertLessEqual(len(briefing(ROOT)), 1400)
        core = (ROOT/"instructions/fangbridge-core.md").read_text()
        self.assertLessEqual(len(core), 4000)
        for stale in ("92 MCP", "fang_call", "SIMPLE→Ollama"):
            self.assertNotIn(stale, core)
    def test_engram_slim_and_secret_guard(self):
        tools = engram.handle({"method": "tools/list", "id": 1})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["engram_search", "engram_save"])
        self.assertLess(len(json.dumps(tools)), 1200)
        self.assertFalse(engram.engram_save("x", "api_key=abc123secret")["saved"])
        legacy = engram.handle({"method": "tools/call", "id": 2, "params": {"name": "engram_sync", "arguments": {}}})
        self.assertIn("error", legacy)
    def test_budget_hook_interactive_cap(self):
        import tempfile
        policy = load_policy(ROOT/"config/budget-policy.toml")
        with tempfile.TemporaryDirectory() as td:
            policy["interactive_session_cache_miss_cap"]=20000; policy["ledger_path"] = f"{td}/l.sqlite3"; policy["checkpoint_dir"] = f"{td}/c"; policy["alert_path"] = f"{td}/a.json"
            import fangbridge.budget_policy as bp; real = bp.load_policy; bp.load_policy = lambda *a, **k: policy
            try:
                budget_hook.handle({"session_id": "s82", "usage": {"input_tokens": 30000, "cache_hit_tokens": 5000}})
                budget_hook.handle({"session_id": "s82", "usage": {"input_tokens": 30000, "cache_hit_tokens": 5000}})
                out = budget_hook.handle({"session_id": "s82", "text": "continua"})
                self.assertIn("Budget soft 100%", out["text"]); self.assertIn("25000/20000", out["text"]); self.assertIn("stessa sessione", out["text"]); self.assertNotIn("sessione fresca", out["text"])
            finally: bp.load_policy = real

if __name__ == "__main__": unittest.main()
