"""Fase80 — Playwright public isolato + Serena potata read-only.

Playwright: CLI @playwright/cli 0.1.27 (Apache-2.0) in prefix isolato,
Chrome di sistema headless, profilo in memoria (isolated), una sola
tab/sessione, origini allowlist esplicite, WebMCP off. Il wrapper
ammette solo azioni di navigazione/lettura/interazione semplice: mai
eval/run-code, upload/drop, cookie/storage/state, tab-new, attach a
profilo loggato, route/request-body, tracing/video. allowedOrigins di
Playwright e' un guardrail (redirect non coperti): il wrapper valida
URL in ingresso e ricontrolla tab/origine dopo ogni azione mutante,
chiudendo la sessione se l'origine esce dall'allowlist. Solo pagine
PUBLIC, nessun login/credenziale; locale solo loopback sintetico con
--allow-local esplicito. Opt-in personale, fuori core/default/daemon.

Serena 2.1.0 (GPL-3.0-or-later) solo come processo esterno isolato
(venv dedicata, nessun codice nel repo): interfaccia tools (mai
REPL), dashboard/GUI/reporting off, progetto read_only, LSP Python
soltanto (pyright 1.1.403 pinnato via ls_path, niente uv/uvx),
fixed_tools = 8 tool simbolici read-only, proxy MCP che filtra
tools/list e rifiuta calls fuori allowlist con timeout duro.
Stato/config/cache fuori dal progetto (zero write nel repo).
Gate RAM NON passato in Fase80 (PSS picco ~278MB > 250MB su
sintetico, codebase-memory ~10MB): stato blocked/osserva, wrapper
disabilitato di default, serve FANG_SERENA_ENABLE=1 esplicito di
operator. Pin/integrita' in config/p1-pins.json; gate in doc105.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fangbridge.security_cli import GuardError, clean_env

P1_BASE = Path.home() / ".local/share/fangbridge/p1"
STATE_BASE = Path.home() / ".local/state/fangbridge"
PW_BIN = P1_BASE / "playwright-cli-0.1.27/node_modules/.bin/playwright-cli"
CHROME_BIN = Path("/usr/bin/google-chrome")
PW_STATE = STATE_BASE / "playwright-public"
PW_SESSION = "fang-public"
PW_ACTIONS = ("open", "goto", "snapshot", "find", "click", "fill",
              "type", "select", "check", "uncheck", "hover", "press",
              "screenshot", "console", "tab-list", "reload",
              "go-back", "go-forward", "close", "status")
PW_MUTATING = {"open", "goto", "click", "fill", "type", "select",
               "check", "uncheck", "press", "reload", "go-back",
               "go-forward"}
PW_FORBIDDEN = ("eval", "run-code", "upload", "drop", "tab-new",
                "tab-close", "tab-select", "attach", "detach",
                "install", "install-browser", "state-load",
                "state-save", "cookie-list", "cookie-get",
                "cookie-set", "cookie-delete", "cookie-clear",
                "localstorage-list", "localstorage-get",
                "localstorage-set", "localstorage-delete",
                "localstorage-clear", "sessionstorage-list",
                "sessionstorage-get", "sessionstorage-set",
                "sessionstorage-delete", "sessionstorage-clear",
                "webmcp-list", "webmcp-call", "route", "route-list",
                "unroute", "requests", "request", "request-headers",
                "request-body", "response-headers", "response-body",
                "tracing-start", "tracing-stop", "video-start",
                "video-stop", "recording-start", "recording-stop",
                "show", "pause-at", "resume", "step-over",
                "dialog-accept", "dialog-dismiss", "delete-data",
                "kill-all", "close-all", "list", "pdf")
OUTPUT_MAX_BYTES = 50 * 1024 * 1024
OUTPUT_RETENTION_DAYS = 7
OUTPUT_CAP_CHARS = 60000

SERENA_BIN = P1_BASE / "serena-2.1.0/venv/bin/serena"
PYRIGHT_BIN = (P1_BASE
               / "serena-2.1.0/pyright-venv/bin/pyright-langserver")
SERENA_STATE = STATE_BASE / "serena-readonly"
SERENA_TOOLS = ("list_dir", "find_file", "get_symbols_overview",
                "find_symbol", "find_referencing_symbols",
                "find_declaration", "search_for_pattern",
                "get_diagnostics_for_file")
SERENA_FORBIDDEN = ("serena_repl", "execute_shell_command",
                    "create_text_file", "replace_symbol_body",
                    "insert_after_symbol", "insert_before_symbol",
                    "delete_lines", "replace_lines", "insert_at_line",
                    "replace_content", "replace_in_files",
                    "rename_symbol", "safe_delete_symbol",
                    "write_memory", "read_memory", "delete_memory",
                    "edit_memory", "rename_memory", "list_memories",
                    "onboarding", "activate_project", "read_file",
                    "initial_instructions", "get_current_config",
                    "open_dashboard", "find_implementations")

_PRIVATE_SUFFIXES = (".local", ".internal", ".lan", ".home",
                     ".intranet", ".corp")
_METADATA_HOSTS = {"metadata.google.internal", "metadata"}


def origin_of(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc.lower()}"


def validate_url(url: str, allow_local: bool = False) -> str:
    """URL PUBLIC https (o loopback sintetico opt-in); fail-closed."""
    if not url or any(c in url for c in " \t\r\n"):
        raise GuardError(f"URL non valido: {url!r}")
    parsed = urlparse(url)
    if parsed.username or parsed.password:
        raise GuardError("URL con credenziali rifiutato (niente login)")
    host = (parsed.hostname or "").lower()
    if not host:
        raise GuardError(f"URL senza host: {url!r}")
    is_loopback = host in ("localhost", "127.0.0.1", "::1")
    if parsed.scheme == "http" and allow_local and is_loopback:
        return url
    if parsed.scheme != "https":
        raise GuardError(
            f"scheme {parsed.scheme!r} rifiutato: solo https public"
            " (http solo loopback con --allow-local)")
    if is_loopback or host in _METADATA_HOSTS or \
            host.endswith(_PRIVATE_SUFFIXES) or "." not in host:
        raise GuardError(f"host non public rifiutato: {host}")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and not ip.is_global:
        raise GuardError(f"IP non globale rifiutato: {host}")
    return url


def validate_origin(origin: str, allow_local: bool = False) -> str:
    parsed = urlparse(origin)
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise GuardError(f"origine deve essere scheme://host[:porta]: "
                         f"{origin!r}")
    validate_url(origin + "/", allow_local)
    return origin_of(origin)


def pw_config(origins: list[str], state: Path = PW_STATE
              ) -> dict[str, Any]:
    """Config CLI: isolata, headless, WebMCP off, origini allowlist."""
    return {
        "browser": {
            "browserName": "chromium",
            "isolated": True,
            "launchOptions": {
                "executablePath": str(CHROME_BIN),
                "headless": True,
                "chromiumSandbox": True,
                "args": ["--no-first-run", "--disable-dev-shm-usage",
                         "--disable-gpu", "--mute-audio"],
            },
            "contextOptions": {
                "viewport": {"width": 1280, "height": 800},
                "serviceWorkers": "block",
                "bypassCSP": False,
                "ignoreHTTPSErrors": False,
                "permissions": [],
                "acceptDownloads": False,
            },
        },
        "webmcp": False,
        "saveSession": False,
        "outputDir": str(state / "output"),
        "outputMaxSize": 10 * 1024 * 1024,
        "network": {"allowedOrigins": origins},
        "timeouts": {"action": 5000, "navigation": 20000,
                     "idle": 300000},
        "console": {"level": "warning"},
        "allowUnrestrictedFileAccess": False,
        "codegen": "none",
        "imageResponses": "omit",
    }


def pw_env(state: Path = PW_STATE) -> dict[str, str]:
    return clean_env({
        "HOME": str(state / "home"),
        "XDG_CONFIG_HOME": str(state / "home/.config"),
        "XDG_CACHE_HOME": str(state / "home/.cache"),
        "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1",
        "PLAYWRIGHT_MCP_WEBMCP": "false",
        "PLAYWRIGHT_MCP_ISOLATED": "true",
        "PLAYWRIGHT_MCP_HEADLESS": "true",
        "DO_NOT_TRACK": "1",
    })


def prune_output(state: Path = PW_STATE,
                 max_bytes: int = OUTPUT_MAX_BYTES,
                 retention_days: int = OUTPUT_RETENTION_DAYS,
                 now: float | None = None) -> dict[str, int]:
    """Retention output: >7 giorni o oltre cap, piu' vecchi prima."""
    out = state / "output"
    removed = 0
    if not out.is_dir():
        return {"removed": 0, "bytes": 0}
    cutoff = (now or time.time()) - retention_days * 86400
    files = sorted((p for p in out.rglob("*") if p.is_file()),
                   key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in files)
    for path in files:
        if path.stat().st_mtime < cutoff or total > max_bytes:
            total -= path.stat().st_size
            path.unlink()
            removed += 1
    return {"removed": removed, "bytes": total}


def _run(cmd: list[str], env: dict[str, str], cwd: Path,
         timeout: int) -> dict[str, Any]:
    start = time.monotonic()
    proc = subprocess.Popen(cmd, env=env, cwd=str(cwd),
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        proc.wait()
        return {"status": "timeout", "exit_code": 124,
                "timeout_seconds": timeout,
                "seconds": round(time.monotonic() - start, 3)}
    return {"status": "ok" if proc.returncode == 0 else "tool_exit",
            "exit_code": proc.returncode,
            "stdout": stdout[:OUTPUT_CAP_CHARS],
            "stderr": stderr[:8000],
            "seconds": round(time.monotonic() - start, 3)}


def _session_file(state: Path) -> Path:
    return state / "session.json"


def _load_session(state: Path) -> dict[str, Any] | None:
    path = _session_file(state)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _pw_cmd(action: str, args: list[str],
            binary: Path | None = None) -> list[str]:
    bin_path = binary or Path(os.environ.get("FANG_PW_BIN",
                                             str(PW_BIN)))
    return [str(bin_path), f"-s={PW_SESSION}", action, *args]


_TAB_URL = re.compile(r"\((https?://[^)]+)\)")


def _check_tabs(state: Path, env: dict[str, str], timeout: int,
                binary: Path | None = None) -> dict[str, Any]:
    """Una tab, origine in allowlist; altrimenti chiudi e rifiuta."""
    session = _load_session(state)
    if session is None:
        return {"status": "no_session"}
    result = _run(_pw_cmd("tab-list", [], binary), env,
                  state / "work", timeout)
    urls = _TAB_URL.findall(result.get("stdout", ""))
    origins = session.get("origins", [])
    bad = [u for u in urls if origin_of(u) not in origins]
    if len(urls) > 1 or bad:
        _run(_pw_cmd("close", [], binary), env, state / "work",
             timeout)
        _session_file(state).unlink(missing_ok=True)
        raise GuardError(
            f"tab/origine fuori allowlist (tabs={len(urls)}, "
            f"origini={sorted({origin_of(u) for u in urls})}, "
            f"ammesse={origins}): sessione chiusa")
    return {"tabs": len(urls), "urls": urls}


def run_pw(action: str, args: list[str] | None = None,
           url: str | None = None,
           allow_origins: list[str] | None = None,
           allow_local: bool = False, timeout: int = 60,
           state: Path = PW_STATE,
           binary: Path | None = None) -> dict[str, Any]:
    """Wrapper Playwright allowlist; exit via dict status/exit_code."""
    args = list(args or [])
    if action in PW_FORBIDDEN or action not in PW_ACTIONS:
        raise GuardError(
            f"azione Playwright {action!r} rifiutata (ammesse: "
            f"{', '.join(PW_ACTIONS)}; mai eval/upload/cookie/"
            "storage/webmcp/tab-new/attach)")
    if timeout <= 0 or timeout > 300:
        raise GuardError("timeout fuori range 1..300")
    bin_path = binary or Path(os.environ.get("FANG_PW_BIN",
                                             str(PW_BIN)))
    if not bin_path.exists():
        return {"status": "blocked_not_installed", "exit_code": 3,
                "binary": str(bin_path)}
    if not CHROME_BIN.exists():
        return {"status": "blocked_no_system_chrome", "exit_code": 3,
                "detail": "Chrome di sistema assente; nessun "
                          "download browser in Fase80"}
    for sub in ("home", "work", "output"):
        (state / sub).mkdir(parents=True, exist_ok=True)
    env = pw_env(state)
    session = _load_session(state)

    if action == "status":
        return {"status": "ok", "exit_code": 0, "session": session,
                "output": prune_output(state)}
    if action == "open":
        if session is not None:
            probe = _run(_pw_cmd("tab-list", [], binary), env,
                         state / "work", min(timeout, 30))
            if probe["exit_code"] == 0 and \
                    _TAB_URL.search(probe.get("stdout", "")):
                raise GuardError("sessione gia' aperta: close prima")
            # Daemon morto per idle-timeout: sessione stale, pulisci.
            _session_file(state).unlink(missing_ok=True)
            session = None
        if not url:
            raise GuardError("open richiede un URL public")
        validate_url(url, allow_local)
        origins = [origin_of(url)]
        for extra in allow_origins or []:
            origins.append(validate_origin(extra, allow_local))
        origins = sorted(set(origins))
        prune_output(state)
        config = state / "config.json"
        config.write_text(json.dumps(pw_config(origins, state),
                                     indent=2), encoding="utf-8")
        config.chmod(0o600)
        _session_file(state).write_text(json.dumps({
            "origins": origins, "allow_local": allow_local,
            "opened_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "profile": "isolated-in-memory", "webmcp": False,
        }, indent=2), encoding="utf-8")
        result = _run(_pw_cmd("open", [url, "--config", str(config),
                                       "--idle-timeout=300000"],
                              binary), env, state / "work", timeout)
        if result["exit_code"] != 0:
            _session_file(state).unlink(missing_ok=True)
            return result
        result["check"] = _check_tabs(state, env, timeout, binary)
        result["origins"] = origins
        return result
    if session is None:
        raise GuardError("nessuna sessione: open <url> prima")
    if action == "close":
        result = _run(_pw_cmd("close", [], binary), env,
                      state / "work", timeout)
        _session_file(state).unlink(missing_ok=True)
        result["output"] = prune_output(state)
        return result
    if action == "goto":
        if not url:
            raise GuardError("goto richiede un URL")
        validate_url(url, bool(session.get("allow_local")))
        if origin_of(url) not in session.get("origins", []):
            raise GuardError(
                f"origine {origin_of(url)} fuori allowlist "
                f"{session.get('origins')}: riapri con "
                "--allow-origin esplicita")
        args = [url]
    if action == "screenshot" and args:
        raise GuardError("screenshot senza filename: output auto "
                         "in dir con retention")
    if any(a.startswith("--") for a in args):
        raise GuardError("opzioni libere rifiutate dal wrapper")
    result = _run(_pw_cmd(action, args, binary), env,
                  state / "work", timeout)
    if action in PW_MUTATING and result["exit_code"] == 0:
        result["check"] = _check_tabs(state, env, timeout, binary)
    return result


def _yaml_list(items: tuple[str, ...] | list[str], indent: str) -> str:
    if not items:
        return " []"
    return "\n" + "\n".join(f"{indent}- {item}" for item in items)


def serena_state_dir(project: Path, state: Path = SERENA_STATE
                     ) -> Path:
    digest = hashlib.sha256(
        str(project).encode("utf-8")).hexdigest()[:16]
    return state / digest


def serena_setup(project: Path, state: Path = SERENA_STATE
                 ) -> tuple[Path, dict[str, str]]:
    """Config Serena fuori progetto: read-only, 8 tool, dashboard off.

    trusted solo per questo progetto (serve a ls_path pyright
    pinnato); activation_command assente/vuoto, symlinks e settings
    restano sotto proxy allowlist + read_only.
    """
    resolved = project.expanduser().resolve()
    if not resolved.is_dir():
        raise GuardError(f"progetto assente: {project}")
    base = serena_state_dir(resolved, state)
    serena_home = base / "serena-home"
    project_data = base / "project-data"
    for sub in (serena_home, project_data, base / "home",
                base / "logs"):
        sub.mkdir(parents=True, exist_ok=True)
    auth_file = base / "auth-secret"
    if auth_file.exists():
        auth = auth_file.read_text(encoding="utf-8").strip()
    else:
        auth = secrets.token_hex(24)
        auth_file.write_text(auth, encoding="utf-8")
        auth_file.chmod(0o600)
    tools_yaml = _yaml_list(SERENA_TOOLS, "  ")
    global_config = f"""language_backend: LSP
agent_interface: tools
line_ending: lf
gui_log_window: false
web_dashboard: false
web_dashboard_open_on_launch: false
web_dashboard_listen_address: 127.0.0.1
log_level: 30
trace_lsp_communication: false
ls_specific_settings:
  python:
    ls_path: "{PYRIGHT_BIN}"
ignored_paths: []
read_only_memory_patterns: [".*"]
ignored_memory_patterns: [".*"]
tool_timeout: 60
excluded_tools: []
included_optional_tools: []
fixed_tools:{tools_yaml}
excluded_apis: []
included_apis: []
base_modes: []
default_modes: []
default_max_tool_answer_chars: 20000
token_count_estimator: CHAR_COUNT
symbol_info_budget: 5
project_serena_folder_location: "{project_data}"
trusted_project_path_patterns:
  - "{resolved}"
auth_secret: "{auth}"
projects: []
"""
    config_path = serena_home / "serena_config.yml"
    config_path.write_text(global_config, encoding="utf-8")
    config_path.chmod(0o600)
    project_config = f"""project_name: "fang-serena-readonly"
language_servers: ["python"]
encoding: "utf-8"
activation_command:
language_backend: LSP
agent_interface: tools
ignore_all_files_in_gitignore: true
ls_specific_settings:
  python:
    ls_path: "{PYRIGHT_BIN}"
ls_workspace_folders: ["."]
ignored_paths: []
read_only: true
excluded_tools: []
included_optional_tools: []
fixed_tools:{tools_yaml}
excluded_apis: []
included_apis: []
default_modes: []
added_modes: []
initial_prompt: ""
symbol_info_budget: 5
read_only_memory_patterns: [".*"]
ignored_memory_patterns: [".*"]
"""
    (project_data / "project.yml").write_text(
        project_config, encoding="utf-8")
    env = clean_env({
        "HOME": str(base / "home"),
        "XDG_CONFIG_HOME": str(base / "home/.config"),
        "XDG_CACHE_HOME": str(base / "home/.cache"),
        "SERENA_HOME": str(serena_home),
        "SERENA_USAGE_REPORTING": "false",
        "DO_NOT_TRACK": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PATH": "/usr/bin:/bin",
    })
    return base, env


def serena_command(project: Path,
                   binary: Path | None = None) -> list[str]:
    bin_path = binary or Path(os.environ.get("FANG_SERENA_BIN",
                                             str(SERENA_BIN)))
    return [str(bin_path), "start-mcp-server",
            "--project", str(project.expanduser().resolve()),
            "--context", "agent",
            "--mode", "planning", "--add-mode", "no-memories",
            "--language-backend", "LSP",
            "--agent-interface", "tools",
            "--transport", "stdio",
            "--enable-web-dashboard", "false",
            "--enable-gui-log-window", "false",
            "--open-web-dashboard", "false",
            "--log-level", "WARNING",
            "--tool-timeout", "60"]


def _slim_schema(node: Any) -> Any:
    """Schema MCP potata: tipi/required/default, niente prosa."""
    if isinstance(node, dict):
        return {k: _slim_schema(v) for k, v in node.items()
                if k not in ("title", "description", "examples",
                             "$schema")}
    if isinstance(node, list):
        return [_slim_schema(v) for v in node]
    return node


def filter_serena_tools(message: dict[str, Any]) -> dict[str, Any]:
    """Proxy: tools/list potata a 8 + schema slim, instructions nota.

    Schema originale 8 tool ~15k char (~3.8k token stimati, sopra
    gate 1500): descrizioni ridotte a prima frase breve e schema
    senza title/description per-parametro, tipi invariati.
    """
    result = message.get("result")
    if isinstance(result, dict):
        if isinstance(result.get("tools"), list):
            slim = []
            for tool in result["tools"]:
                if tool.get("name") not in SERENA_TOOLS:
                    continue
                desc = str(tool.get("description", "")).strip()
                desc = desc.split("\n")[0][:140]
                slim.append({
                    "name": tool["name"],
                    "description": desc,
                    "inputSchema": _slim_schema(
                        tool.get("inputSchema", {})),
                })
            result["tools"] = slim
        if "instructions" in result:
            result["instructions"] = (
                "Serena read-only Fase80: 8 tool simbolici, "
                "progetto read_only, LSP Python. Nessun editing, "
                "shell, memoria o REPL.")
    return message


def proxy_serena(cmd: list[str], env: dict[str, str],
                 timeout: int = 60, stdin: Any = None,
                 stdout: Any = None, stderr: Any = None) -> int:
    """Proxy stdio MCP: allowlist call, timeout duro, kill gruppo."""
    if timeout <= 0 or timeout > 300:
        raise GuardError("timeout fuori range 1..300")
    if os.environ.get("FANG_SERENA_ENABLE") != "1":
        print(json.dumps({
            "status": "blocked_not_enabled",
            "detail": "Serena gate RAM Fase80 non passato "
                      "(PSS ~278MB > 250MB, doc105); wrapper "
                      "disabilitato, serve FANG_SERENA_ENABLE=1 "
                      "di operator"}), file=sys.stderr)
        return 3
    if not Path(cmd[0]).exists():
        print(json.dumps({"status": "blocked_not_installed",
                          "binary": cmd[0]}), file=sys.stderr)
        return 3
    if not PYRIGHT_BIN.exists():
        print(json.dumps({"status": "blocked_no_pyright",
                          "binary": str(PYRIGHT_BIN)}),
              file=sys.stderr)
        return 3
    proc = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,
                            stderr=stderr or sys.stderr,
                            text=True, bufsize=1,
                            start_new_session=True)
    src = stdin or sys.stdin
    dst = stdout or sys.stdout
    lock = threading.Lock()
    pending: dict[Any, float] = {}

    def pump_out() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            with lock:
                pending.pop(msg.get("id"), None)
            dst.write(json.dumps(filter_serena_tools(msg)) + "\n")
            dst.flush()

    thread = threading.Thread(target=pump_out, daemon=True)
    thread.start()
    try:
        for line in src:
            if not line.strip():
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("method") == "tools/call":
                name = str(msg.get("params", {}).get("name", ""))
                if name not in SERENA_TOOLS:
                    dst.write(json.dumps({
                        "jsonrpc": "2.0", "id": msg.get("id"),
                        "error": {"code": -32602,
                                  "message": f"tool {name!r} fuori "
                                             "allowlist Fase80 "
                                             "(read-only, 8 tool)"}})
                        + "\n")
                    dst.flush()
                    continue
            if msg.get("method") and msg.get("id") is not None:
                with lock:
                    pending[msg.get("id")] = time.monotonic()
            assert proc.stdin is not None
            proc.stdin.write(line if line.endswith("\n")
                             else line + "\n")
            proc.stdin.flush()
            if msg.get("method") in ("tools/call", "initialize",
                                     "tools/list"):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    with lock:
                        if not pending:
                            break
                    if proc.poll() is not None:
                        break
                    time.sleep(0.02)
                with lock:
                    stuck = bool(pending)
                if stuck:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        proc.kill()
                    dst.write(json.dumps({
                        "jsonrpc": "2.0", "id": msg.get("id"),
                        "error": {"code": -32000,
                                  "message": "timeout Fase80: "
                                             "processo ucciso"}})
                        + "\n")
                    dst.flush()
                    return 124
    finally:
        for pipe in (proc.stdin, proc.stdout):
            try:
                if pipe:
                    pipe.close()
            except OSError:
                pass
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
    return 0


__all__ = ["CHROME_BIN", "PW_ACTIONS", "PW_BIN", "PW_FORBIDDEN",
           "PW_STATE", "PYRIGHT_BIN", "SERENA_BIN",
           "SERENA_FORBIDDEN", "SERENA_STATE", "SERENA_TOOLS",
           "GuardError", "filter_serena_tools", "origin_of",
           "proxy_serena", "prune_output", "pw_config", "pw_env",
           "run_pw", "serena_command", "serena_setup",
           "serena_state_dir", "validate_origin", "validate_url"]
