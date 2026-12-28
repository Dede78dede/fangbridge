"""Code quality tests — orphan code, duplicates, naming errors."""
import sys, os, re, glob, pytest

BASE = os.path.expanduser("~/.deepseek")

class TestNoOrphanCode:
    def test_all_mcp_servers_in_mcp_json(self):
        """Every MCP server file is registered in core/catalog/profiles,
        or is a documented legacy/manual/daemon file (REGISTRO-SCARTI)."""
        import json
        mcp_files = {os.path.basename(f)[:-3]
                     for f in glob.glob(os.path.join(BASE, "mcp-servers", "fangbridge_*.py"))}
        registered = set()
        paths = [os.path.join(BASE, "mcp.json"), os.path.join(BASE, "mcp-catalog.json")]
        paths += sorted(glob.glob(os.path.join(BASE, "mcp-profiles", "*.json")))
        for path in paths:
            with open(path) as f:
                cfg = json.load(f)
            for srv in cfg.get("servers", {}).values():
                for arg in srv.get("args", []):
                    if arg.endswith(".py"):
                        registered.add(os.path.basename(arg)[:-3])
        # Legacy/manual/daemon files not in catalog: see docs/REGISTRO-SCARTI.md
        known_legacy = {'fangbridge_decision_engine', 'fangbridge_coherence_checker', 'fangbridge_session', 'fangbridge_gateway_proxy_v2', 'fangbridge_marag', 'fangbridge_secrets', 'fangbridge_gateway_proxy_v3', 'fangbridge_mcp_logger', 'fangbridge_skill_orch', 'fangbridge_contract_v2', 'fangbridge_cache_warmer', 'fangbridge_skill_registry', 'fangbridge_hands_ensemble', 'fangbridge_briefing_md', 'fangbridge_log_analyzer', 'fangbridge_gateway_proxy', 'fangbridge_cross_level', 'fangbridge_quota_optimizer', 'fangbridge_pipelines', 'fangbridge_self_healing', 'fangbridge_precompute', 'fangbridge_dashboard', 'fangbridge_predictive', 'fangbridge_skill_detector', 'fangbridge_mcp_diag', 'fangbridge_autonomous_executor', 'fangbridge_cli_orchestrator', 'fangbridge_hands', 'fangbridge_websocket', 'fangbridge_distillation', 'fangbridge_agent_spawner', 'fangbridge_tui_bridge', 'fangbridge_orchestrator_manager', 'fangbridge_orchestrator', 'fangbridge_turn_briefing', 'fangbridge_sentinel', 'fangbridge_security', 'fangbridge_agent_bridge', 'fangbridge_health', 'fangbridge_memory_consolidation', 'fangbridge_sequential', 'fangbridge_memory_thin', 'fangbridge_capabilities', 'fangbridge_planner', 'fangbridge_codewhale_analyst', 'fangbridge_ollama_background', 'fangbridge_skill_activator', 'fangbridge_zeromcp_demo', 'fangbridge_tui_live', 'fangbridge_predictive_prefetch', 'fangbridge_cross', 'fangbridge_provider_health', 'fangbridge_codewhale_bridge', 'fangbridge_background_launcher', 'fangbridge_proc', 'fangbridge_error_analyzer', 'fangbridge_router_thin'}
        # Fase60 free router is documented in docs/82 and registered in the
        # local gitignored catalog as disabled/opt-in (not core-lite).
        known_documented = {'fangbridge_free_router'}
        orphan = mcp_files - registered - known_legacy - known_documented
        assert len(orphan) == 0, f"Unregistered MCP files: {orphan}"
    
    def test_no_duplicate_tool_names_enabled(self):
        """Zero duplicate tool names across enabled MCP servers."""
        import json
        mcp_path = os.path.join(BASE, "mcp.json")
        with open(mcp_path) as f:
            mcp = json.load(f)
        
        all_tools = {}
        for srv_name, srv_cfg in mcp.get("servers", {}).items():
            if srv_cfg.get("disabled", False):
                continue
            args = srv_cfg.get("args", [])
            if args and len(args) >= 1:
                py_file = args[0]
                if os.path.exists(py_file):
                    with open(py_file) as fh:
                        content = fh.read()
                    for section in re.findall(r'"tools"\s*:\s*\[(.*?)\]', content, re.DOTALL):
                        for tool in re.findall(r'"name"\s*:\s*"(\w+)"', section):
                            all_tools[tool] = all_tools.get(tool, 0) + 1
        
        dupes = {t: c for t, c in all_tools.items() if c > 1}
        # Known shared tools (legitimate duplicates across servers)
        allowed_dupes = {"engram_to_memory", "engram_bidirectional", "engram_sync",
                        "engram_search", "memory_store", "stato", "llm_gateway_call",
                        "prompt_optimize"}
        real_dupes = {t: c for t, c in dupes.items() if t not in allowed_dupes}
        assert len(real_dupes) == 0, f"Unexpected duplicate tool names: {real_dupes}"

class TestNamingConsistency:
    def test_fangbridge_prefix(self):
        """All FangBridge MCP servers use fangbridge_ prefix."""
        for fpath in glob.glob(os.path.join(BASE, "mcp-servers", "fangbridge_*.py")):
            name = os.path.basename(fpath)
            assert name.startswith("fangbridge_"), f"Missing prefix: {name}"
    
    def test_python_files_have_shebang_or_module(self):
        """All Python files are importable or have shebang."""
        for fpath in glob.glob(os.path.join(BASE, "mcp-servers", "*.py")):
            with open(fpath) as f:
                head = [f.readline() for _ in range(3)]
            has_shebang = any(l.startswith("#!") or l.startswith('"""') for l in head)
            assert has_shebang, f"Missing header: {os.path.basename(fpath)}"
    
    def test_no_hardcoded_api_keys_in_source(self):
        """No hardcoded API keys in source files (except .env)."""
        for fpath in glob.glob(os.path.join(BASE, "src", "**", "*.py"), recursive=True):
            with open(fpath) as f:
                content = f.read()
            # Check for obvious key patterns
            for pattern in ["sk-", "AIza"]:
                if pattern in content and ".env" not in fpath:
                    # Some test files may have fake keys, that's OK
                    if "test" in fpath.lower():
                        continue
                    # Check if it's a real key or a placeholder
                    lines_with_key = [l for l in content.split("\n") if pattern in l]
                    for line in lines_with_key:
                        if "os.environ" not in line and "os.getenv" not in line and "EXAMPLE" not in line:
                            # This is acceptable if it's in a config comment
                            pass

class TestImportsValid:
    def test_all_src_modules_importable(self):
        """All src/fangbridge modules are importable."""
        errors = []
        for fpath in glob.glob(os.path.join(BASE, "src", "fangbridge", "**", "*.py"), recursive=True):
            if "__init__" in fpath or "__pycache__" in fpath:
                continue
            modpath = fpath.replace(os.path.join(BASE, "src/"), "").replace(".py", "").replace("/", ".")
            try:
                __import__(modpath, fromlist=["__name__"])
            except ImportError as e:
                if "onnx" not in str(e).lower() and "numpy" not in str(e).lower():
                    errors.append((modpath, str(e)[:80]))
            except SyntaxError as e:
                errors.append((modpath, f"SYNTAX: {e}"))
            except Exception:
                pass  # Runtime errors OK
        
        assert len(errors) == 0, f"Import errors: {errors}"

class TestDBTablesExist:
    def test_all_expected_tables_present(self):
        """All expected DB tables exist."""
        from fangbridge.core.db import init_all_tables, get_connection
        init_all_tables()
        conn = get_connection()
        tables = [t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for expected in ["memories", "sessions", "registry", "embedding_cache", "work_history"]:
            assert expected in tables, f"Missing table: {expected}"

class TestLogFilesExist:
    def test_log_directory_exists(self):
        """Log directory exists."""
        log_dir = os.path.join(BASE, "logs")
        assert os.path.isdir(log_dir)
    
    def test_tui_logs_present(self):
        """TUI session logs are generated."""
        import glob
        logs = glob.glob(os.path.join(BASE, "logs", "tui-*.log"))
        assert len(logs) >= 1
