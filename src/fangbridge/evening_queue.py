"""Fase247 — coda serale seriale approvata (pattern Sleepytoken in FangBridge).

Niente mining autonomo di note/sessioni, niente agenti paralleli, niente
merge/push/deploy automatici. operator approva ogni task (--operator-ok);
la coda esegue in serie (un solo running, lock su file), con cap
token/tempo dichiarati, branch separato proposto, report mattutino.
L'esecuzione vera resta all'agente/operatore: qui stato, gate e report.
Stato fuori repo 700/600, mai segreti (SECRET rifiutato), nessun daemon.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

STATE_DIR = Path("~/.local/state/fangbridge/evening-queue").expanduser()
MAX_TOKEN_CAP = 50_000
MAX_MINUTES_CAP = 240


class QueueError(ValueError):
    pass


def _state_path(state_dir: Path | None = None) -> Path:
    return (state_dir or STATE_DIR) / "queue.json"


def _load(state_dir: Path | None = None) -> dict[str, Any]:
    path = _state_path(state_dir)
    if not path.exists():
        return {"tasks": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(state: dict[str, Any], state_dir: Path | None = None) -> None:
    path = _state_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def add_task(title: str, spec: str, *, operator_ok: bool,
             data_class: str = "internal", token_cap: int = 20_000,
             minutes_cap: int = 60,
             state_dir: Path | None = None) -> dict[str, Any]:
    if not operator_ok:
        raise QueueError("task serale solo con approvazione operator "
                         "(--operator-ok); niente mining autonomo")
    dc = str(data_class).lower()
    if dc == "secret":
        raise QueueError("SECRET mai in coda serale/agente/provider")
    if dc not in ("public", "internal"):
        raise QueueError(f"data-class non ammessa: {dc}")
    if not title.strip() or not spec.strip():
        raise QueueError("titolo e spec obbligatori")
    token_cap = max(1_000, min(int(token_cap), MAX_TOKEN_CAP))
    minutes_cap = max(5, min(int(minutes_cap), MAX_MINUTES_CAP))
    task = {
        "id": uuid.uuid4().hex[:12], "title": title.strip()[:200],
        "spec": spec.strip()[:8000],
        "spec_sha256": hashlib.sha256(spec.encode()).hexdigest(),
        "data_class": dc, "token_cap": token_cap,
        "minutes_cap": minutes_cap, "status": "approved",
        "branch": f"evening/{time.strftime('%Y%m%d')}-"
                  f"{uuid.uuid4().hex[:6]}",
        "created_at": int(time.time()), "started_at": None,
        "finished_at": None, "outcome": None,
        "merge": "manual_operator_only", "push": "forbidden",
        "deploy": "forbidden", "external_actions": "forbidden",
    }
    state = _load(state_dir)
    state["tasks"].append(task)
    _save(state, state_dir)
    return task


def list_tasks(state_dir: Path | None = None) -> list[dict[str, Any]]:
    return _load(state_dir)["tasks"]


def claim_next(state_dir: Path | None = None) -> dict[str, Any] | None:
    """Claim seriale: lock esclusivo, un solo running alla volta."""
    path = _state_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    lock_path = path.parent / "queue.lock"
    with open(lock_path, "a+", encoding="utf-8") as lock:
        os.chmod(lock_path, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = _load(state_dir)
        if any(t["status"] == "running" for t in state["tasks"]):
            return None
        for task in state["tasks"]:
            if task["status"] == "approved":
                task["status"] = "running"
                task["started_at"] = int(time.time())
                _save(state, state_dir)
                return task
        return None


def complete_task(task_id: str, *, quality: float | None,
                  criticals: int, summary: str,
                  tests: str = "",
                  state_dir: Path | None = None) -> dict[str, Any]:
    state = _load(state_dir)
    for task in state["tasks"]:
        if task["id"] == task_id:
            if task["status"] != "running":
                raise QueueError(f"task {task_id} non running "
                                 f"({task['status']})")
            task["status"] = "done"
            task["finished_at"] = int(time.time())
            task["outcome"] = {
                "quality": quality, "criticals": int(criticals),
                "summary": summary.strip()[:2000],
                "tests": tests.strip()[:1000],
                "merge": "manual_operator_only",
            }
            _save(state, state_dir)
            return task
    raise QueueError(f"task ignoto {task_id}")


def morning_report(state_dir: Path | None = None) -> dict[str, Any]:
    tasks = list_tasks(state_dir)
    return {
        "approved": sum(t["status"] == "approved" for t in tasks),
        "running": [t["id"] for t in tasks if t["status"] == "running"],
        "done": [{"id": t["id"], "title": t["title"],
                  "branch": t["branch"], "outcome": t["outcome"]}
                 for t in tasks if t["status"] == "done"],
        "merge": "manual_operator_only; conflitti = task mattutino",
        "push_deploy_external": "forbidden",
    }
