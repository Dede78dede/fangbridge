#!/usr/bin/env python3
"""FangBridge Lean LSP minimo — profilo matematica opt-in (Fase 39).

Stato su local-host (2026-12-22): toolchain Lean **assente** e non installata
in questa fase: il download ufficiale e' ~0,5 GB (release v4.30.0,
asset linux ~496 MB) su macchina 3,4 GB RAM/swap ~95%, contro il
vincolo "niente download pesanti/Mathlib". Questo server e' quindi
pronto ma degradato onestamente: senza binario ogni tool backend
risponde ``backend_unavailable`` tipizzato, mai un falso successo.

Design read-only prima (scheda ``lean-lsp`` in docs/esperimenti):
- ``lean_status``: presenza binario, toolchain pinnata del progetto,
  stato dei gate. Nessun subprocess pesante.
- ``lean_diagnostics`` / ``lean_goals`` / ``lean_hover``: sessione LSP
  effimera per chiamata (``lean --server``, initialize, didOpen,
  publishDiagnostics / ``$/lean/plainGoal`` / ``textDocument/hover``,
  shutdown). File solo dentro il progetto pinnato, contenuto opzionale
  in memoria (mai scritto su disco), limiti dimensione/tempo/output.
  Nota epistemica: aprire un file in Lean esegue elaborazione
  (tattiche, ``#eval``): "read-only" qui significa nessuna scrittura
  filesystem/rete da parte nostra, non assenza di calcolo. Per questo
  il progetto e' minimo, senza Mathlib ne' dipendenze, e il timeout e'
  rigido con kill del processo.
- ``lean_build`` / ``lean_run`` / ``lean_search``: **gate chiusi di
  default**. Si aprono solo con env esplicita nel profilo
  (``FANG_LEAN_ALLOW_BUILD=1`` ecc.) e il gate L1 li classifica ask
  (pattern ``lean_(build|run|search)``). Build/run eseguono codice
  Lean arbitrario del progetto: mai di default. Search e' solo locale
  nel progetto (grep testuale bounded); ricerca remota non
  implementata (query minimizzate = nessuna query che esce).

Env: ``FANG_LEAN_BIN`` (default: ``lean`` in PATH o ``~/.elan/bin/lean``),
``FANG_LEAN_PROJECT`` (default: ``<repo>/lean-minimal``),
``FANG_LEAN_LAKE`` (default: ``lake`` accanto a lean o in PATH).
Subprocess con env ripulita (PATH/HOME), niente shell, niente segreti.
Rollback: rimozione dal profilo matematica (docs/59-fase39-lean-lsp.md).
"""
from __future__ import annotations

import contextlib
import json
import os
import select
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MAX_CONTENT_CHARS = 65536
MAX_OUTPUT_CHARS = 12000
LSP_TIMEOUT_S = 20
BUILD_TIMEOUT_S = 120
PINNED_TOOLCHAIN_FALLBACK = "leanprover/lean4:v4.30.0"
GATES = {
    "lean_build": "FANG_LEAN_ALLOW_BUILD",
    "lean_run": "FANG_LEAN_ALLOW_RUN",
    "lean_search": "FANG_LEAN_ALLOW_SEARCH",
}


def _project_dir() -> str:
    env = os.environ.get("FANG_LEAN_PROJECT")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(repo, "lean-minimal")


def _lean_bin() -> str | None:
    env = os.environ.get("FANG_LEAN_BIN")
    if env:
        return env if os.path.isfile(env) and os.access(env, os.X_OK) else None
    found = shutil.which("lean")
    if found:
        return found
    elan = os.path.expanduser("~/.elan/bin/lean")
    return elan if os.path.isfile(elan) and os.access(elan, os.X_OK) else None


def _lake_bin() -> str | None:
    env = os.environ.get("FANG_LEAN_LAKE")
    if env:
        return env if os.path.isfile(env) and os.access(env, os.X_OK) else None
    lean = _lean_bin()
    if lean:
        sibling = os.path.join(os.path.dirname(lean), "lake")
        if os.path.isfile(sibling) and os.access(sibling, os.X_OK):
            return sibling
    return shutil.which("lake")


def _pinned_toolchain() -> str:
    path = os.path.join(_project_dir(), "lean-toolchain")
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip() or PINNED_TOOLCHAIN_FALLBACK
    except OSError:
        return PINNED_TOOLCHAIN_FALLBACK


def _gate_open(tool: str) -> bool:
    return os.environ.get(GATES[tool], "") == "1"


def _unavailable(tool: str) -> dict:
    return {
        "error": "backend_unavailable",
        "tool": tool,
        "detail": (
            "toolchain Lean assente su questa macchina (Fase 39: "
            "download ufficiale ~0,5 GB rinviato, vedi "
            "docs/59-fase39-lean-lsp.md e REGISTRO-SCARTI). "
            "Nessun risultato prodotto: non interpretare come verifica."
        ),
        "pinned_toolchain": _pinned_toolchain(),
        "epistemic_status": "unverified_backend_absent",
    }


def _gate_closed(tool: str) -> dict:
    return {
        "error": "gate_closed",
        "tool": tool,
        "detail": (
            f"{tool} esegue codice Lean o cerca nel progetto: gate "
            f"chiuso di default. Apertura solo con {GATES[tool]}=1 "
            "nel profilo matematica, decisione operator, gate L1 ask."
        ),
        "epistemic_status": "not_executed_gate_closed",
    }


def lean_status() -> dict:
    lean = _lean_bin()
    return {
        "backend_available": lean is not None,
        "lean_bin": lean,
        "lake_bin": _lake_bin(),
        "project_dir": _project_dir(),
        "project_exists": os.path.isdir(_project_dir()),
        "pinned_toolchain": _pinned_toolchain(),
        "mathlib": False,
        "gates": {tool: _gate_open(tool) for tool in GATES},
        "read_only_tools": ["lean_status", "lean_diagnostics",
                            "lean_goals", "lean_hover"],
        "gated_tools": sorted(GATES),
        "epistemic_status": ("backend_present_unverified"
                             if lean else "unverified_backend_absent"),
    }


def _resolve_file(rel: str) -> tuple[str | None, dict | None]:
    """File .lean dentro il progetto pinnato, niente traversal."""
    if not isinstance(rel, str) or not rel.endswith(".lean"):
        return None, {"error": "invalid_file",
                      "detail": "serve un path relativo .lean nel progetto"}
    project = os.path.realpath(_project_dir())
    full = os.path.realpath(os.path.join(project, rel))
    if full != project and not full.startswith(project + os.sep):
        return None, {"error": "path_outside_project",
                      "detail": "file fuori dal progetto Lean pinnato"}
    return full, None


def _read_content(full: str, content) -> tuple[str | None, dict | None]:
    if content is not None:
        if not isinstance(content, str):
            return None, {"error": "invalid_content"}
        if len(content) > MAX_CONTENT_CHARS:
            return None, {"error": "content_too_large",
                          "detail": f"max {MAX_CONTENT_CHARS} caratteri"}
        return content, None
    try:
        with open(full, encoding="utf-8") as fh:
            text = fh.read(MAX_CONTENT_CHARS + 1)
    except OSError as exc:
        return None, {"error": "file_unreadable", "detail": str(exc)}
    if len(text) > MAX_CONTENT_CHARS:
        return None, {"error": "content_too_large",
                      "detail": f"max {MAX_CONTENT_CHARS} caratteri"}
    return text, None


class _LspSession:
    """Sessione LSP effimera, framing Content-Length, timeout rigido."""

    def __init__(self, lean_bin: str, project: str):
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": os.path.expanduser("~")}
        self.proc = subprocess.Popen(
            [lean_bin, "--server"], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=project, env=env)
        self._id = 0
        self.diagnostics: list = []

    def _send(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self.proc.stdin.write(header + body)
        self.proc.stdin.flush()

    def _read_exact(self, count: int, deadline: float,
                    initial: bytes = b"") -> bytes | None:
        body = initial
        while len(body) < count:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            ready, _, _ = select.select([self.proc.stdout], [], [],
                                        remaining)
            if not ready:
                return None
            chunk = os.read(self.proc.stdout.fileno(),
                            min(65536, count - len(body)))
            if not chunk:
                return None
            body += chunk
        return body

    def _read_message(self, deadline: float) -> dict | None:
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self._read_exact(len(buf) + 1, deadline, buf)
            if chunk is None:
                return None
            buf = chunk
        header, _, rest = buf.partition(b"\r\n\r\n")
        length = None
        for line in header.split(b"\r\n"):
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":", 1)[1].strip())
        if length is None:
            return None
        body = self._read_exact(length, deadline, rest)
        if body is None:
            return None
        try:
            return json.loads(body[:length].decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def request(self, method: str, params: dict, deadline: float):
        self._id += 1
        rid = self._id
        self._send({"jsonrpc": "2.0", "id": rid,
                    "method": method, "params": params})
        while time.monotonic() < deadline:
            msg = self._read_message(deadline)
            if msg is None:
                return None
            if msg.get("method") == "textDocument/publishDiagnostics":
                self.diagnostics = (msg.get("params", {})
                                    .get("diagnostics", []))
                continue
            if msg.get("id") == rid:
                return msg.get("result")
        return None

    def notify(self, method: str, params: dict) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def collect_diagnostics(self, deadline: float, quiet_s: float = 1.5):
        """Attende publishDiagnostics finche' il flusso tace quiet_s."""
        last = time.monotonic()
        while time.monotonic() < deadline:
            wait = min(quiet_s - (time.monotonic() - last),
                       deadline - time.monotonic())
            if wait <= 0:
                break
            msg = self._read_message(time.monotonic() + wait)
            if msg is None:
                break
            last = time.monotonic()
            if msg.get("method") == "textDocument/publishDiagnostics":
                self.diagnostics = (msg.get("params", {})
                                    .get("diagnostics", []))

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.notify("exit", {})
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except Exception:
            with contextlib.suppress(Exception):
                self.proc.kill()


def _lsp_call(tool: str, args: dict) -> dict:
    lean = _lean_bin()
    if lean is None:
        return _unavailable(tool)
    full, err = _resolve_file(args.get("file", ""))
    if err:
        return err
    content, err = _read_content(full, args.get("content"))
    if err:
        return err
    line = args.get("line", 0)
    character = args.get("character", 0)
    if (not isinstance(line, int) or not isinstance(character, int)
            or line < 0 or character < 0 or line > 100000
            or character > 10000):
        return {"error": "invalid_position"}
    project = _project_dir()
    uri = "file://" + full
    deadline = time.monotonic() + LSP_TIMEOUT_S
    session = _LspSession(lean, project)
    try:
        session.request("initialize", {
            "processId": None,
            "rootUri": "file://" + os.path.realpath(project),
            "capabilities": {},
        }, deadline)
        session.notify("initialized", {})
        session.notify("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": "lean", "version": 1,
            "text": content}})
        if tool == "lean_diagnostics":
            session.collect_diagnostics(deadline)
            diags = session.diagnostics
            errors = [d for d in diags if d.get("severity") == 1]
            sorries = [d for d in diags
                       if "sorry" in str(d.get("message", "")).lower()]
            return {
                "file": args.get("file"),
                "diagnostics": diags[:50],
                "error_count": len(errors),
                "sorry_warnings": len(sorries),
                "epistemic_status": (
                    "kernel_checked_no_errors_no_sorry"
                    if not errors and not sorries
                    else "diagnostics_present_not_verified"),
            }
        position = {"line": line, "character": character}
        if tool == "lean_goals":
            session.collect_diagnostics(
                min(deadline, time.monotonic() + 5), quiet_s=0.5)
            result = session.request("$/lean/plainGoal", {
                "textDocument": {"uri": uri}, "position": position},
                deadline)
            return {"file": args.get("file"), "position": position,
                    "goals": result,
                    "epistemic_status": "lsp_goal_state"}
        result = session.request("textDocument/hover", {
            "textDocument": {"uri": uri}, "position": position}, deadline)
        return {"file": args.get("file"), "position": position,
                "hover": result, "epistemic_status": "lsp_hover"}
    except Exception as exc:  # backend rotto: errore tipizzato, mai crash
        return {"error": "lsp_failure", "detail": str(exc)[:500],
                "epistemic_status": "unverified_lsp_failure"}
    finally:
        session.close()


def _bounded_run(argv: list, cwd: str, timeout: int) -> dict:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
           "HOME": os.path.expanduser("~")}
    try:
        proc = subprocess.run(argv, cwd=cwd, env=env, timeout=timeout,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "detail": f"oltre {timeout}s",
                "epistemic_status": "inconclusive_timeout"}
    except OSError as exc:
        return {"error": "spawn_failure", "detail": str(exc)[:500]}
    out = (proc.stdout + proc.stderr)[:MAX_OUTPUT_CHARS]
    return {"returncode": proc.returncode, "output": out,
            "epistemic_status": ("command_succeeded"
                                 if proc.returncode == 0
                                 else "command_failed")}



def _search_local(project: str, args: dict) -> dict:
    query = args.get("query", "")
    if not isinstance(query, str) or not (2 <= len(query) <= 120):
        return {"error": "invalid_query",
                "detail": "query locale 2-120 caratteri, nessuna rete"}
    hits = []
    for root, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in (".lake", ".git")]
        for name in sorted(f for f in files if f.endswith(".lean")):
            path = os.path.join(root, name)
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    lines = list(enumerate(fh, 1))
            except OSError:
                continue
            for lineno, text in lines:
                if query in text:
                    hits.append({"file": os.path.relpath(path, project),
                                 "line": lineno,
                                 "text": text.strip()[:200]})
            if len(hits) >= 50:
                return {"query": query, "hits": hits[:50], "remote": False,
                        "epistemic_status": "local_text_search_only"}
    return {"query": query, "hits": hits, "remote": False,
            "epistemic_status": "local_text_search_only"}

def _gated(tool: str, args: dict) -> dict:
    if not _gate_open(tool):
        return _gate_closed(tool)
    project = _project_dir()
    if tool != "lean_search":  # search locale non richiede il backend
        lean = _lean_bin()
        if lean is None:
            return _unavailable(tool)
    if tool == "lean_build":
        lake = _lake_bin()
        if lake is None:
            return _unavailable(tool)
        target = args.get("target", "")
        argv = [lake, "build"] + ([target] if isinstance(target, str)
                                  and target.replace(".", "").replace(
                                      "_", "").replace("-", "").isalnum()
                                  else [])
        return _bounded_run(argv, project, BUILD_TIMEOUT_S)
    if tool == "lean_run":
        full, err = _resolve_file(args.get("file", ""))
        if err:
            return err
        return _bounded_run([lean, full], project, BUILD_TIMEOUT_S)
    return _search_local(project, args)


TOOLS = [
    ("lean_status",
     "Stato backend Lean: binario, toolchain pinnata, gate. Read-only.",
     {}, []),
    ("lean_diagnostics",
     "Diagnostiche LSP di un file .lean del progetto pinnato "
     "(content opzionale in memoria). Read-only, backend assente = "
     "errore tipizzato, mai falsa verifica.",
     {"file": "string", "content": "string"}, ["file"]),
    ("lean_goals",
     "Goal state LSP ($/lean/plainGoal) a line/character (0-based).",
     {"file": "string", "line": "integer", "character": "integer",
      "content": "string"}, ["file", "line", "character"]),
    ("lean_hover",
     "Hover LSP (tipo/doc) a line/character (0-based).",
     {"file": "string", "line": "integer", "character": "integer",
      "content": "string"}, ["file", "line", "character"]),
    ("lean_build",
     "lake build del progetto minimo. GATE: FANG_LEAN_ALLOW_BUILD=1 "
     "+ conferma L1; chiuso di default.",
     {"target": "string"}, []),
    ("lean_run",
     "Esegue un file .lean del progetto. GATE: "
     "FANG_LEAN_ALLOW_RUN=1 + conferma L1; chiuso di default.",
     {"file": "string"}, ["file"]),
    ("lean_search",
     "Ricerca testuale locale nel progetto (nessuna rete). GATE: "
     "FANG_LEAN_ALLOW_SEARCH=1 + conferma L1; chiuso di default.",
     {"query": "string"}, ["query"]),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    args = args or {}
    if name == "lean_status":
        return lean_status()
    if name in ("lean_diagnostics", "lean_goals", "lean_hover"):
        return _lsp_call(name, args)
    if name in GATES:
        return _gated(name, args)
    return {"error": f"tool sconosciuto: {name}"}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-lean", "1.0", handler, TOOLS,
          timeout=BUILD_TIMEOUT_S + 30)
