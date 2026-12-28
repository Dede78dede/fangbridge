"""Fase79 — DiffCI (blocked) / DBHub snapshot, opt-in personale semplice.

DiffCI 0.3.105: wrapper CLI allowlist observe/select(plan)/explain,
mai init/hook/check/verify/run/MCP. Telemetria/update spenti da env
(DO_NOT_TRACK=1, DIFFCI_NO_SEND=1, DIFFCI_SHARE_USAGE=0) + --no-send.
Gate backtest NON eseguito in Fase79 (execution-risk check sul
pacchetto scaricato): wrapper disabilitato di default, serve
FANG_DIFFCI_ENABLE=1 esplicito di operator; stato registry blocked.

DBHub 2.6.0: solo stdio su snapshot SQLite copia 0444 mode=ro,
config generata con execute_sql readonly+max_rows, search_objects e
custom tool fisso; proxy MCP filtra tools/list e tools/call a
allowlist. readonly DBHub e' guardrail, non boundary: il boundary
e' snapshot 0444 + mode=ro + dir non scrivibile. query_timeout
DBHub e' ignorato su SQLite (verificato nel dist 2.6.0): il timeout
e' imposto dal proxy uccidendo il child. Nessun core/default/daemon,
nessun auto-install; pin in config/p1-pins.json.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from fangbridge.security_cli import GuardError, clean_env

P1_BASE = Path.home() / ".local/share/fangbridge/p1"
DIFFCI_BIN = P1_BASE / "diffci-0.3.105/node_modules/.bin/diffci"
DBHUB_BIN = P1_BASE / "dbhub-2.6.0/node_modules/.bin/dbhub"
DIFFCI_ACTIONS = ("observe", "select", "explain")
# Tool DBHub ammessi dal proxy (suffisso source snapshot incluso).
DBHUB_ALLOWED = re.compile(
    r"^(execute_sql|search_objects|fang_tables)(_snapshot)?$")
REV = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/~^-]{0,127}$")


def diffci_env() -> dict[str, str]:
    return clean_env({
        "DO_NOT_TRACK": "1", "DIFFCI_NO_SEND": "1",
        "DIFFCI_SHARE_USAGE": "0", "DIFFCI_NO_FEEDBACK_PROMPT": "1",
        "HOME": str(P1_BASE / "home"),
        "XDG_CONFIG_HOME": str(P1_BASE / "home/.config"),
        "XDG_CACHE_HOME": str(P1_BASE / "home/.cache"),
    })


def diffci_command(action: str, repo: Path, base: str | None = None,
                   head: str = "HEAD", test: str | None = None,
                   paths: list[str] | None = None,
                   binary: Path | None = None,
                   ) -> tuple[list[str], dict[str, str]]:
    """Comando DiffCI allowlist; tutto il resto rifiutato."""
    if action not in DIFFCI_ACTIONS:
        raise GuardError(
            f"azione DiffCI {action!r} rifiutata "
            f"(ammesse: {', '.join(DIFFCI_ACTIONS)}; mai "
            "init/hook/check/verify/run/mcp)")
    resolved = repo.expanduser().resolve()
    if not (resolved / ".git").exists():
        raise GuardError(f"repo git assente: {repo}")
    for rev in (base, head):
        if rev is not None and not REV.match(rev):
            raise GuardError(f"rev non valida: {rev!r}")
    bin_path = binary or Path(os.environ.get(
        "FANG_DIFFCI_BIN", str(DIFFCI_BIN)))
    if action == "observe":
        cmd = [str(bin_path), "observe", "--no-send",
               "--repo", str(resolved)]
        if base:
            cmd += ["--base", base, "--head", head]
    elif action == "select":  # select = plan advisory, non esegue test
        if not base:
            raise GuardError("select richiede --base")
        cmd = [str(bin_path), "plan", "--base", base, "--head", head,
               "--repo", str(resolved)]
    else:  # explain
        if not test or test.startswith("-"):
            raise GuardError("explain richiede un test")
        cmd = [str(bin_path), "explain", test, "--repo",
               str(resolved), "--json"]
        if paths:
            if any(p.startswith("-") for p in paths):
                raise GuardError("paths non validi")
            cmd += ["--paths", *paths]
    return cmd, diffci_env()


def run_diffci(cmd: list[str], env: dict[str, str],
               timeout: int) -> dict[str, Any]:
    """Esegue solo con opt-in esplicito; default blocked/disabled."""
    if os.environ.get("FANG_DIFFCI_ENABLE") != "1":
        return {"status": "blocked_not_enabled", "exit_code": 3,
                "detail": "DiffCI gate backtest non passato in "
                          "Fase79 (doc104); wrapper disabilitato, "
                          "serve FANG_DIFFCI_ENABLE=1 di operator"}
    if timeout <= 0:
        raise GuardError("timeout deve essere > 0")
    if not Path(cmd[0]).exists():
        return {"status": "blocked_not_installed", "exit_code": 3,
                "binary": cmd[0]}
    Path(env["HOME"]).mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    try:
        proc = subprocess.run(cmd, env=env, timeout=timeout,
                              capture_output=True, text=True,
                              check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "exit_code": 124,
                "timeout_seconds": timeout}
    return {"status": "ok" if proc.returncode == 0 else "tool_exit",
            "exit_code": proc.returncode, "stdout": proc.stdout,
            "stderr": proc.stderr,
            "seconds": round(time.monotonic() - start, 3)}


def make_snapshot(source: Path, dest_dir: Path) -> Path:
    """Snapshot SQLite coerente (backup API), copia 0444."""
    src = source.expanduser().resolve()
    if not src.is_file():
        raise GuardError(f"DB sorgente assente: {source}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    snap = dest_dir / "snapshot.db"
    if snap.exists():
        snap.chmod(0o644)
        snap.unlink()
    con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    try:
        out = sqlite3.connect(str(snap))
        try:
            con.backup(out)
        finally:
            out.close()
    finally:
        con.close()
    snap.chmod(0o444)
    return snap


def dbhub_config(snapshot: Path, max_rows: int = 100) -> str:
    """Config DBHub stdio: readonly+max_rows, custom tool fisso."""
    if not 1 <= max_rows <= 1000:
        raise GuardError("max_rows fuori range 1..1000")
    dsn = f"sqlite://{snapshot}?mode=ro"
    return (
        "# Generata da fang-dbhub-snapshot (Fase79): solo snapshot ro.\n"
        "[[sources]]\n"
        'id = "snapshot"\n'
        f'dsn = "{dsn}"\n'
        "connection_timeout = 5\n"
        "query_timeout = 5\n\n"
        "[[tools]]\n"
        'name = "execute_sql"\n'
        'source = "snapshot"\n'
        "readonly = true\n"
        f"max_rows = {max_rows}\n\n"
        "[[tools]]\n"
        'name = "search_objects"\n'
        'source = "snapshot"\n\n'
        "[[tools]]\n"
        'name = "fang_tables"\n'
        'source = "snapshot"\n'
        'description = "Elenca tabelle dello snapshot (sola lettura)"\n'
        "statement = \"SELECT name, type FROM sqlite_master "
        "WHERE type IN ('table','view') ORDER BY name LIMIT 100\"\n"
        "readonly = true\n"
        f"max_rows = {max_rows}\n")


def dbhub_command(config: Path, binary: Path | None = None,
                  ) -> tuple[list[str], dict[str, str]]:
    bin_path = binary or Path(os.environ.get(
        "FANG_DBHUB_BIN", str(DBHUB_BIN)))
    # Solo stdio: nessun --transport http, nessun --dsn libero.
    cmd = [str(bin_path), "--transport", "stdio",
           "--config", str(config)]
    env = clean_env({"DO_NOT_TRACK": "1",
                     "HOME": str(P1_BASE / "home"),
                     "XDG_CONFIG_HOME": str(P1_BASE / "home/.config"),
                     "XDG_CACHE_HOME": str(P1_BASE / "home/.cache")})
    return cmd, env


def filter_tools(message: dict[str, Any]) -> dict[str, Any]:
    """Filtra tools/list alla allowlist (proxy MCP)."""
    result = message.get("result")
    if isinstance(result, dict) and isinstance(
            result.get("tools"), list):
        result["tools"] = [
            t for t in result["tools"]
            if DBHUB_ALLOWED.match(str(t.get("name", "")))]
    return message


def proxy_dbhub(cmd: list[str], env: dict[str, str],
                timeout: int = 10,
                stdin: Any = None, stdout: Any = None) -> int:
    """Proxy stdio MCP: allowlist call, timeout duro per richiesta."""
    if not Path(cmd[0]).exists():
        print(json.dumps({"status": "blocked_not_installed",
                          "binary": cmd[0]}), file=sys.stderr)
        return 3
    Path(env["HOME"]).mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True,
                            bufsize=1)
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
            dst.write(json.dumps(filter_tools(msg)) + "\n")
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
                if not DBHUB_ALLOWED.match(name):
                    dst.write(json.dumps({
                        "jsonrpc": "2.0", "id": msg.get("id"),
                        "error": {"code": -32602,
                                  "message": f"tool {name!r} fuori "
                                             "allowlist Fase79"}})
                        + "\n")
                    dst.flush()
                    continue
                with lock:
                    pending[msg.get("id")] = time.monotonic()
            assert proc.stdin is not None
            proc.stdin.write(line if line.endswith("\n")
                             else line + "\n")
            proc.stdin.flush()
            # Timeout: se la call non risponde, uccidi il child.
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                with lock:
                    if not pending:
                        break
                time.sleep(0.02)
            with lock:
                stuck = bool(pending)
            if stuck:
                proc.kill()
                dst.write(json.dumps({
                    "jsonrpc": "2.0", "id": msg.get("id"),
                    "error": {"code": -32000,
                              "message": "timeout Fase79: child "
                                         "ucciso"}}) + "\n")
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
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    return 0


def rss_mb() -> float:
    """RSS processo corrente (MB), per eval."""
    try:
        for line in Path("/proc/self/status").read_text(
                encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        pass
    return 0.0


__all__ = ["DIFFCI_ACTIONS", "DBHUB_ALLOWED", "GuardError",
           "dbhub_command", "dbhub_config", "diffci_command",
           "diffci_env", "filter_tools", "make_snapshot",
           "proxy_dbhub", "rss_mb", "run_diffci"]
