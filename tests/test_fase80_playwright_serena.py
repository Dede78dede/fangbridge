"""Fase80: guard Playwright public + Serena potata read-only."""
import io
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.playwright_serena import (PW_FORBIDDEN, SERENA_TOOLS,
                                          filter_serena_tools,
                                          origin_of, proxy_serena,
                                          prune_output, pw_config,
                                          run_pw, serena_command,
                                          serena_setup,
                                          validate_origin,
                                          validate_url)
from fangbridge.security_cli import GuardError


class TestPlaywrightGuard(unittest.TestCase):
    def test_url_public_solo_https(self):
        self.assertEqual(validate_url("https://example.com/x"),
                         "https://example.com/x")
        for bad in ("http://example.com", "file:///etc/passwd",
                    "data:text/html,x", "javascript:alert(1)",
                    "https://user:pw@example.com",
                    "https://127.0.0.1/admin",
                    "https://192.0.2.1", "https://192.0.2.1",
                    "https://router.local", "https://intranet",
                    "https://metadata.google.internal"):
            with self.assertRaises(GuardError, msg=bad):
                validate_url(bad)
        self.assertEqual(
            validate_url("http://127.0.0.1:8765/", allow_local=True),
            "http://127.0.0.1:8765/")
        with self.assertRaises(GuardError):
            validate_url("http://192.0.2.1/", allow_local=True)

    def test_origin_e_config_isolata(self):
        self.assertEqual(validate_origin("https://example.com"),
                         "https://example.com")
        with self.assertRaises(GuardError):
            validate_origin("https://example.com/path")
        cfg = pw_config(["https://example.com"])
        self.assertTrue(cfg["browser"]["isolated"])
        self.assertTrue(
            cfg["browser"]["launchOptions"]["headless"])
        self.assertEqual(
            cfg["browser"]["launchOptions"]["executablePath"],
            "/usr/bin/google-chrome")
        self.assertFalse(cfg["webmcp"])
        self.assertFalse(cfg["allowUnrestrictedFileAccess"])
        self.assertEqual(cfg["network"]["allowedOrigins"],
                         ["https://example.com"])
        blob = json.dumps(cfg)
        for bad in ("userDataDir", "storageState", "cdpEndpoint",
                    "extension", "persistent"):
            self.assertNotIn(bad, blob)

    def test_azioni_unsafe_rifiutate(self):
        for action in ("eval", "run-code", "upload", "cookie-set",
                       "localstorage-get", "state-save",
                       "webmcp-call", "tab-new", "attach",
                       "install-browser", "route"):
            self.assertIn(action, PW_FORBIDDEN)
            with self.assertRaises(GuardError, msg=action):
                run_pw(action, ["x"])

    def test_retention_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            out = state / "output"
            out.mkdir()
            old = out / "old.yml"
            old.write_text("x" * 10)
            past = time.time() - 8 * 86400
            os.utime(old, (past, past))
            new = out / "new.yml"
            new.write_text("y" * 10)
            result = prune_output(state)
            self.assertEqual(result["removed"], 1)
            self.assertFalse(old.exists())
            self.assertTrue(new.exists())


class TestSerenaGuard(unittest.TestCase):
    def test_otto_tool_read_only(self):
        self.assertEqual(len(SERENA_TOOLS), 8)
        for bad in ("execute_shell_command", "write_memory",
                    "serena_repl", "replace_symbol_body",
                    "activate_project"):
            self.assertNotIn(bad, SERENA_TOOLS)
        msg = {"result": {"tools": [
            {"name": name} for name in
            (*SERENA_TOOLS, "execute_shell_command",
             "write_memory", "serena_repl")],
            "instructions": "x" * 5000}}
        filtered = filter_serena_tools(msg)
        self.assertEqual(
            [t["name"] for t in filtered["result"]["tools"]],
            list(SERENA_TOOLS))
        self.assertLess(len(filtered["result"]["instructions"]),
                        200)

    def test_setup_fuori_progetto_e_comando(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            (project / "a.py").write_text("x = 1\n")
            base, env = serena_setup(project,
                                     state=Path(tmp) / "state")
            self.assertFalse((project / ".serena").exists())
            global_cfg = (base / "serena-home"
                          / "serena_config.yml").read_text()
            project_cfg = (base / "project-data"
                           / "project.yml").read_text()
            for needle in ("agent_interface: tools",
                           "web_dashboard: false",
                           "gui_log_window: false",
                           "base_modes: []", "ls_path:"):
                self.assertIn(needle, global_cfg)
            for needle in ("read_only: true",
                           'language_servers: ["python"]',
                           "activation_command:\n"):
                self.assertIn(needle, project_cfg)
            self.assertEqual(env["SERENA_USAGE_REPORTING"], "false")
            cmd = serena_command(project)
            joined = " ".join(cmd)
            self.assertIn("--agent-interface tools", joined)
            self.assertIn("--enable-web-dashboard false", joined)
            self.assertIn("--transport stdio", joined)
            self.assertNotIn("repl", joined)

    def test_proxy_rifiuta_call_fuori_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "fake-serena"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json,sys\n"
                "for line in sys.stdin:\n"
                "    m=json.loads(line)\n"
                "    if m.get('method')=='tools/list':\n"
                "        print(json.dumps({'jsonrpc':'2.0',"
                "'id':m['id'],'result':{'tools':["
                "{'name':'find_symbol'},"
                "{'name':'execute_shell_command'}]}}),"
                "flush=True)\n"
                "    elif m.get('id') is not None:\n"
                "        print(json.dumps({'jsonrpc':'2.0',"
                "'id':m['id'],'result':{'ok':True}}),"
                "flush=True)\n")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            os.environ["FANG_SERENA_ENABLE"] = "1"
            self.addCleanup(os.environ.pop, "FANG_SERENA_ENABLE",
                            None)
            # PYRIGHT_BIN reale puo' mancare in CI: il proxy lo
            # richiede; se assente il test verifica blocked=3.
            from fangbridge import playwright_serena as ps
            if not ps.PYRIGHT_BIN.exists():
                code = proxy_serena([str(fake)], {}, 5,
                                    stdin=io.StringIO(""),
                                    stdout=io.StringIO())
                self.assertEqual(code, 3)
                return
            requests = "\n".join(json.dumps(r) for r in [
                {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "execute_shell_command",
                            "arguments": {"command": "id"}}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "find_symbol",
                            "arguments": {}}},
            ]) + "\n"
            out = io.StringIO()
            code = proxy_serena([str(fake)], dict(os.environ), 5,
                                stdin=io.StringIO(requests),
                                stdout=out)
            self.assertEqual(code, 0)
            lines = [json.loads(line)
                     for line in out.getvalue().splitlines()]
            tools = lines[0]["result"]["tools"]
            self.assertEqual([t["name"] for t in tools],
                             ["find_symbol"])
            self.assertIn("error", lines[1])
            self.assertEqual(lines[2]["result"], {"ok": True})

    def test_serena_disabilitata_di_default(self):
        os.environ.pop("FANG_SERENA_ENABLE", None)
        code = proxy_serena(["/nonexistent/serena"], {}, 5,
                            stdin=io.StringIO(""),
                            stdout=io.StringIO())
        self.assertEqual(code, 3)

    def test_origin_helper(self):
        self.assertEqual(origin_of("https://Example.COM:8443/x"),
                         "https://example.com:8443")


if __name__ == "__main__":
    unittest.main()
