"""Static and configuration quality checks for the public checkout."""
import ast
from collections import Counter
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG_SOURCE_ALIASES = {"fangbridge-prompt-opt": "fangbridge_prompt_optimizer"}


def _static_tool_names(path: Path) -> list[str]:
    """Read literal MCP tool names from public source without importing servers."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: list[str] = []
    extracted_dicts: set[int] = set()

    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        values = {
            key.value: value
            for key, value in zip(node.keys, node.values)
            if isinstance(key, ast.Constant) and isinstance(key.value, str)
        }
        name = values.get("name")
        if "inputSchema" in values and isinstance(name, ast.Constant) and isinstance(name.value, str):
            names.append(name.value)
            extracted_dicts.add(id(node))

    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(target, ast.Name) and target.id == "TOOLS" for target in targets):
            continue
        value = node.value
        if isinstance(value, ast.Dict):
            names.extend(key.value for key in value.keys if isinstance(key, ast.Constant) and isinstance(key.value, str))
        elif isinstance(value, (ast.List, ast.Tuple)):
            for item in value.elts:
                if not isinstance(item, ast.Dict) or id(item) in extracted_dicts:
                    continue
                for key, tool_value in zip(item.keys, item.values):
                    if isinstance(key, ast.Constant) and key.value == "name" and isinstance(tool_value, ast.Constant) and isinstance(tool_value.value, str):
                        names.append(tool_value.value)
                        break
    return names


class TestPublicMCPInventory:
    def test_public_python_sources_match_risk_map_inventory(self):
        risk_map = json.loads((ROOT / "config/mcp-risk-map.json").read_text(encoding="utf-8"))
        listed = set(risk_map["modules"])
        sources = {path.name for path in (ROOT / "mcp-servers").glob("*.py")}
        assert sources == listed, {
            "source_without_risk_map_entry": sorted(sources - listed),
            "risk_map_entry_without_source": sorted(listed - sources),
        }

    def test_catalogued_modules_match_versioned_public_registry(self):
        risk_map = json.loads((ROOT / "config/mcp-risk-map.json").read_text(encoding="utf-8"))
        catalog = json.loads(
            (ROOT / "config/examples/mcp-catalog.json").read_text(encoding="utf-8")
        )["servers"]
        source_names = {path.stem for path in (ROOT / "mcp-servers").glob("*.py")}
        source_aliases = {source: name for name, source in CATALOG_SOURCE_ALIASES.items()}
        registered: dict[str, str] = {}

        for module_filename, metadata in risk_map["modules"].items():
            assert "catalog_status" in metadata, f"Missing catalog_status: {module_filename}"
            status = metadata["catalog_status"]
            if status is None:
                continue

            module_name = Path(module_filename).stem
            assert module_name in source_names, f"Risk-map source is missing: {module_filename}"
            catalog_name = source_aliases.get(module_name)
            if catalog_name is None:
                catalog_name = module_name if module_name in catalog else module_name.replace("_", "-")
            assert catalog_name in catalog, (
                f"Risk-map module {module_filename} declares catalog status {status!r} "
                f"but has no versioned public catalog entry (expected {catalog_name!r})"
            )
            assert catalog_name not in registered, (
                f"Catalog entry {catalog_name!r} maps to both {registered.get(catalog_name)!r} "
                f"and {module_filename!r}"
            )
            assert catalog[catalog_name]["_status"] == status, (
                f"Catalog status drift for {module_filename}: risk-map={status!r}, "
                f"catalog={catalog[catalog_name]['_status']!r}"
            )
            registered[catalog_name] = module_filename

    def test_static_tool_names_are_unique_across_public_sources(self):
        # Use only the checked-in public catalog to determine the enabled set.
        catalog = json.loads((ROOT / "config/examples/mcp-catalog.json").read_text(encoding="utf-8"))
        contradictory = {
            name: {"enabled": config.get("enabled"), "disabled": config.get("disabled")}
            for name, config in catalog["servers"].items()
            if config.get("enabled") is config.get("disabled")
        }
        assert not contradictory, f"MCP catalog enabled/disabled flags disagree: {contradictory}"
        enabled_names = {
            CATALOG_SOURCE_ALIASES.get(name, name.replace("-", "_"))
            for name, config in catalog["servers"].items()
            if config.get("enabled") is True and name.startswith("fangbridge-")
        }
        sources = {path.stem: path for path in (ROOT / "mcp-servers").glob("fangbridge_*.py")}
        assert enabled_names <= sources.keys(), {
            "enabled_catalog_sources_missing": sorted(enabled_names - sources.keys())
        }
        selected = [sources[name] for name in sorted(enabled_names)]
        owners = {}
        for path in selected:
            for name in set(_static_tool_names(path)):
                owners.setdefault(name, []).append(path.name)
        duplicates = {name: sorted(paths) for name, paths in owners.items() if len(paths) > 1}
        assert not duplicates, f"Duplicate tool names across MCP sources: {duplicates}"

    def test_static_tool_names_are_unique_within_each_source(self):
        duplicates = {}
        for path in (ROOT / "mcp-servers").glob("fangbridge_*.py"):
            counts = Counter(_static_tool_names(path))
            repeated = {name: count for name, count in counts.items() if count > 1}
            if repeated:
                duplicates[path.name] = repeated
        assert not duplicates, f"Duplicate tool names within MCP source files: {duplicates}"


class TestPublicMCPConfiguration:
    def test_example_config_matches_core_lite_profile(self):
        config = json.loads((ROOT / "config/examples/mcp.json").read_text(encoding="utf-8"))
        profile = json.loads(
            (ROOT / "config/examples/mcp-profiles/core-lite.json").read_text(encoding="utf-8")
        )
        assert set(config["servers"]) == set(profile["servers"])
        assert set(config["servers"]) == {"Engram", "codebase-memory", "fangbridge-contract"}

    def test_public_mcp_fixture_has_no_machine_launch_details(self):
        config = json.loads((ROOT / "config/examples/mcp.json").read_text(encoding="utf-8"))
        for server in config["servers"].values():
            assert isinstance(server, dict)
            assert not ({"command", "args", "env", "url"} & set(server))


class TestNamingConsistency:
    def test_fangbridge_server_names_have_prefix(self):
        for path in (ROOT / "mcp-servers").glob("fangbridge_*.py"):
            assert path.name.startswith("fangbridge_"), f"Missing prefix: {path.name}"

    def test_server_python_files_have_module_headers(self):
        for path in (ROOT / "mcp-servers").glob("*.py"):
            lines = path.read_text(encoding="utf-8").splitlines()[:3]
            assert any(line.startswith("#!") or line.startswith('"""') for line in lines), path.name

    def test_source_has_no_real_provider_key_literals(self):
        pattern = re.compile(r"(?:sk-[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,})")
        matches = []
        for path in (ROOT / "src/fangbridge").rglob("*.py"):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if pattern.search(line):
                    matches.append(f"{path.relative_to(ROOT)}:{number}")
        assert not matches, f"Possible provider key literals: {matches}"


class TestSourceIntegrity:
    def test_all_src_modules_parse_without_import_side_effects(self):
        errors = []
        for path in (ROOT / "src/fangbridge").rglob("*.py"):
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError as error:
                errors.append(f"{path.relative_to(ROOT)}:{error.lineno}: {error.msg}")
        assert not errors, f"Source syntax errors: {errors}"

    def test_all_src_modules_import_in_guarded_subprocess(self, tmp_path):
        source_root = ROOT / "src" / "fangbridge"
        modules = sorted(
            "fangbridge." + path.relative_to(source_root).with_suffix("").as_posix().replace("/", ".")
            for path in source_root.rglob("*.py")
            if path.name != "__init__.py" and "__pycache__" not in path.parts
        )
        assert modules, "No public source modules found for import smoke"

        home = tmp_path / "home"
        home.mkdir()
        bootstrap = tmp_path / "bootstrap"
        bootstrap.mkdir()
        guard_log = tmp_path / "blocked-effects.log"
        (bootstrap / "sitecustomize.py").write_text(
            """import os, socket, subprocess, threading, urllib.request
def _blocked(*args, **kwargs):
    with open(os.environ['FANGBRIDGE_IMPORT_GUARD_LOG'], 'a', encoding='utf-8') as stream:
        stream.write('blocked\\n')
    raise RuntimeError('external effects blocked during import smoke')
socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
# urllib3 probes IPv6 by binding localhost during import; preload clients
# while outbound connects are already blocked, before blocking bind/listen.
try:
    import requests
    requests.sessions.Session.request = _blocked
except Exception:
    pass
try:
    import httpx
    httpx.Client.send = _blocked
    httpx.AsyncClient.send = _blocked
except Exception:
    pass
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
os.system = _blocked
threading.Thread.start = _blocked
for _name in ('fork', 'forkpty', 'posix_spawn', 'posix_spawnp', 'spawnl', 'spawnle',
              'spawnlp', 'spawnlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe',
              'execv', 'execve', 'execl', 'execlp', 'execle', 'execlpe', 'execvp', 'execvpe'):
    if hasattr(os, _name):
        setattr(os, _name, _blocked)
""",
            encoding="utf-8",
        )
        driver = """import importlib, json, sys
errors = []
optional = []
for name in sys.argv[1:]:
    try:
        importlib.import_module(name)
    except ImportError as error:
        if any(item in str(error).lower() for item in ('onnx', 'numpy')):
            optional.append({'module': name, 'error': str(error)})
        else:
            errors.append({'module': name, 'error': str(error)})
    except Exception as error:
        errors.append({'module': name, 'error': f'{type(error).__name__}: {error}'})
print(json.dumps({'errors': errors, 'optional': optional}))
"""
        env = {
            "PATH": os.defpath,
            "HOME": str(home),
            "PYTHONPATH": os.pathsep.join(
                (str(bootstrap), str(ROOT / "src"), str(ROOT / "mcp-servers"))
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
            "FANGBRIDGE_IMPORT_GUARD_LOG": str(guard_log),
        }
        completed = subprocess.run(
            [sys.executable, "-c", driver, *modules],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stderr[-2000:]
        report = json.loads(completed.stdout.splitlines()[-1])
        assert report["errors"] == [], f"Source import errors: {report['errors']}"
        assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
            f"Import attempted network, child process, listener, or thread: "
            f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
        )

    def test_expected_database_tables_are_created_in_temporary_database(self, tmp_path):
        from fangbridge.core import db

        original_pool = db._pool
        original_db_path = db.DB_PATH
        test_pool = {}
        try:
            db._pool = test_pool
            db.DB_PATH = str(tmp_path / "fangbridge.db")
            db.init_all_tables()
            connection = db.get_connection()
            tables = {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            assert {"memories", "sessions", "registry", "embedding_cache", "work_history"} <= tables
            assert "memories_fts" in tables
        finally:
            try:
                for connection in tuple(test_pool.values()):
                    connection.close()
            finally:
                test_pool.clear()
                db._pool = original_pool
                db.DB_PATH = original_db_path


class TestPublicCheckoutPrivacy:
    def test_runtime_logs_are_not_committed_to_public_root(self):
        assert not (ROOT / "logs").exists()

    def test_log_directory_exists(self):
        import pytest

        pytest.skip(
            "NOT VERIFIABLE in sanitized public checkout: historical assertion requires a generated host-local "
            "deployment log directory. Owner: deployment/TUI logging maintainer. Remedy: add a versioned synthetic "
            "log fixture or a separately gated deployment check."
        )

    def test_tui_logs_present(self):
        import pytest

        pytest.skip(
            "NOT VERIFIABLE in sanitized public checkout: historical assertion requires generated host-local "
            "TUI logs. Owner: deployment/TUI logging maintainer. Remedy: add a versioned synthetic log fixture "
            "or a separately gated deployment check."
        )
