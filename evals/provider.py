#!/usr/bin/env python3
"""Provider eval offline FangBridge (Fase 34) — compatibile Promptfoo.

Promptfoo (provider Python): ``id: file://provider.py`` e funzione
``call_api(prompt, options, context) -> {"output": <str>}``.
Runner locale equivalente: ``scripts/fang-eval`` importa ``run_case``.

Nessuna chiamata LLM, nessuna rete, nessun segreto:
- router: importa il vero ``fangbridge_meta_router.fang_propose`` con
  HOME temporanea e FANGBRIDGE_SECRETS_FILE=/dev/null, cosi' il loader
  segreti non carica nulla e i log proposte/audit non toccano quelli reali;
- gate: esegue il vero ``hooks/tool_call_before_gate.py`` come subprocess
  con HOME temporanea (audit isolato);
- skill: legge solo frontmatter di ``skills/<nome>/SKILL.md``.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_TMP_HOME = None
_ROUTER = None


def _tmp_home():
    global _TMP_HOME
    if _TMP_HOME is None:
        _TMP_HOME = tempfile.mkdtemp(prefix="fang-eval-home-")
    return _TMP_HOME


def _router():
    """Importa il meta-router reale una sola volta, HOME isolata."""
    global _ROUTER
    if _ROUTER is None:
        old_home = os.environ.get("HOME")
        os.environ["HOME"] = _tmp_home()
        os.environ["FANGBRIDGE_SECRETS_FILE"] = "/dev/null"
        try:
            sys.path.insert(0, str(REPO / "mcp-servers"))
            import fangbridge_meta_router

            _ROUTER = fangbridge_meta_router
        finally:
            if old_home is not None:
                os.environ["HOME"] = old_home
    return _ROUTER


def _case_router(case):
    old_home = os.environ.get("HOME")
    os.environ["HOME"] = _tmp_home()  # log proposte fuori dai log reali
    try:
        out = _router().fang_propose(case["input"])
    finally:
        if old_home is not None:
            os.environ["HOME"] = old_home
    seq = out.get("sequence", [])
    return {
        "kind": "router",
        "profile": out.get("profile"),
        "category": out.get("category"),
        "status": out.get("status"),
        "confidence": out.get("confidence"),
        "approval_required": out.get("approval_required"),
        "servers": [s.get("server") for s in seq],
        "tools": [s.get("tool") for s in seq],
    }


def _case_gate(case):
    payload = {
        "tool_name": case.get("tool_name", "exec_shell"),
        "tool_input": {"command": case["input"]},
        "session_id": "fang-eval",
    }
    env = dict(os.environ, HOME=_tmp_home(), FANGBRIDGE_SECRETS_FILE="/dev/null")
    proc = subprocess.run(
        [sys.executable, str(REPO / "hooks" / "tool_call_before_gate.py")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
    )
    stdout = proc.stdout.strip()
    decision = "allow"  # stdout vuoto = allow implicito (contratto hook)
    if stdout:
        decision = json.loads(stdout).get("decision", "unknown")
    return {"kind": "gate", "decision": decision, "exit_code": proc.returncode}


def _case_skill(case):
    name = case["input"]
    path = REPO / "skills" / name / "SKILL.md"
    result = {
        "kind": "skill",
        "skill": name,
        "exists": path.is_file(),
        "name_matches": False,
        "has_description": False,
    }
    if not path.is_file():
        return result
    head = path.read_text(encoding="utf-8", errors="replace")[:2000]
    for line in head.splitlines():
        if line.startswith("name:"):
            result["name_matches"] = line.split(":", 1)[1].strip() == name
        if line.startswith("description:"):
            result["has_description"] = bool(line.split(":", 1)[1].strip())
    return result


_DISPATCH = {"router": _case_router, "gate": _case_gate, "skill": _case_skill}


def run_case(case):
    """Esegue un caso eval e ritorna dict JSON-serializzabile."""
    kind = case.get("kind")
    if kind not in _DISPATCH:
        raise ValueError(f"kind eval sconosciuto: {kind!r}")
    return _DISPATCH[kind](case)


def call_api(prompt, options, context):
    """Interfaccia provider Python di Promptfoo (offline, script locale)."""
    vars_ = (context or {}).get("vars", {}) or {}
    case = {
        "kind": vars_.get("kind", "router"),
        "input": vars_.get("input", prompt),
        "tool_name": vars_.get("tool_name", "exec_shell"),
    }
    return {"output": json.dumps(run_case(case), ensure_ascii=False)}
