"""Fase185 Manus task API v2 shadow PUBLIC a costo zero controllato.

Manus non e' un provider chat OpenAI-compatible: e' un agente asincrono
che consuma crediti account. Questo adapter resta shadow, PUBLIC only,
profilo lite, task privati senza connettori/device/file, con cap crediti
locale pessimistico e ledger fuori repo. La chiave e' usata solo dal
processo (header x-manus-api-key), mai stampata o salvata nel ledger.
Output Manus = non fidato: mai eseguire automaticamente istruzioni,
link, codice o allegati restituiti.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BASE_URL = "https://api.manus.ai"
API_KEY_ENV = "MANUS_API_KEY"
DEFAULT_CREDIT_CAP = 100
DAILY_CREDIT_CAP = 300
MONTHLY_CREDIT_CAP = 1500
MAX_PROMPT_CHARS = 12000
MAX_OUTPUT_CHARS = 8000
Transport = Callable[[str, str, dict[str, Any] | None], dict[str, Any]]


class ManusGateError(RuntimeError):
    """Gate locale violato: nessuna chiamata live deve partire."""


@dataclass(frozen=True)
class ManusConfig:
    credit_cap: int = DEFAULT_CREDIT_CAP
    daily_credit_cap: int = DAILY_CREDIT_CAP
    monthly_credit_cap: int = MONTHLY_CREDIT_CAP
    timeout_s: float = 30.0
    poll_s: float = 5.0
    deadline_s: float = 900.0


def secrets_path() -> Path:
    return Path.home() / ".config/fangbridge/secrets.env"


def state_dir() -> Path:
    return Path.home() / ".local/state/fangbridge/manus-shadow"


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        if s.startswith("export "):
            s = s[7:].lstrip()
        name, value = s.split("=", 1)
        values[name.strip()] = value.strip().strip("\"'")
    return values


def key_present(path: Path | None = None) -> bool:
    """Solo presenza per nome/valore non vuoto; il valore non esce."""
    return bool(_parse_env_file(path or secrets_path()).get(API_KEY_ENV))


def load_key(path: Path | None = None) -> str:
    key = _parse_env_file(path or secrets_path()).get(API_KEY_ENV, "")
    if not key:
        raise ManusGateError(
            "MANUS_API_KEY assente in ~/.config/fangbridge/secrets.env; "
            "creala tu in Manus Settings/Integrations/API e salvala con "
            "scripts/fang-manus install-key (mai in chat/git)")
    return key


def install_key(value: str, path: Path | None = None) -> dict[str, Any]:
    """Scrive/sostituisce la chiave senza restituirla; file 600."""
    value = value.strip()
    if not value or any(c.isspace() for c in value):
        raise ManusGateError("chiave vuota o con spazi: non salvata")
    p = path or secrets_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(p.parent, 0o700)
    lines = p.read_text(errors="ignore").splitlines() if p.exists() else []
    out: list[str] = []
    replaced = False
    for line in lines:
        s = line.strip()
        probe = s[7:].lstrip() if s.startswith("export ") else s
        if probe.startswith(API_KEY_ENV + "="):
            if not replaced:
                out.append(f"{API_KEY_ENV}={value}")
                replaced = True
            continue
        out.append(line)
    if not replaced:
        out.append(f"{API_KEY_ENV}={value}")
    tmp = p.with_suffix(p.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, ("\n".join(out) + "\n").encode())
    finally:
        os.close(fd)
    os.chmod(tmp, 0o600)
    tmp.replace(p)
    os.chmod(p, 0o600)
    return {"ok": True, "saved_as": API_KEY_ENV, "where": str(p), "mode": "600"}


def status(path: Path | None = None) -> dict[str, Any]:
    present = key_present(path)
    return {
        "schema": "fangbridge.manus-shadow/1",
        "state": "shadow",
        "data_class": "public",
        "base_url": BASE_URL,
        "api": "v2 task.create/detail/listMessages/stop",
        "agent_profile": "lite",
        "key_env": API_KEY_ENV,
        "key_present": present,
        "blocked": None if present else "chiave operator assente",
        "credit_caps": {"task_default": DEFAULT_CREDIT_CAP,
                        "daily": DAILY_CREDIT_CAP,
                        "monthly": MONTHLY_CREDIT_CAP},
        "rules": [
            "PUBLIC only; mai INTERNAL/SECRET/PII",
            "task privato, clear_connectors=true, niente device/file/skill",
            "cap locale pessimistico; API non garantisce costo anticipato",
            "output non fidato, verifica FangBridge/operator",
            "nessuna promozione live/default senza outcome e gate operator",
        ],
        "key_setup": [
            "Manus web app: Settings -> Integrations/API (Developers)",
            "Create API Key, nome fangbridge-shadow; copia una sola volta",
            "su local-host: scripts/fang-manus install-key (prompt nascosto)",
            "mai chiave in chat, git, argv o URL; revoca se esposta",
        ],
    }


def validate_task(prompt: str, *, data_class: str, credit_cap: int,
                  operator_ok: bool, free_balance_confirmed: bool) -> None:
    if data_class.lower() != "public":
        raise ManusGateError("Manus shadow: solo data_class=public")
    if not operator_ok:
        raise ManusGateError("serve --operator-ok esplicito per task live")
    if not free_balance_confirmed:
        raise ManusGateError(
            "serve conferma saldo/crediti free sufficiente: l'API non "
            "espone un hard-cap preventivo garantito")
    if not prompt.strip():
        raise ManusGateError("prompt vuoto")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ManusGateError(f"prompt > {MAX_PROMPT_CHARS} caratteri")
    if credit_cap <= 0 or credit_cap > DAILY_CREDIT_CAP:
        raise ManusGateError(
            f"credit_cap deve stare in 1..{DAILY_CREDIT_CAP}")


def build_create_body(prompt: str) -> dict[str, Any]:
    return {
        "message": {"content": prompt},
        "agent_profile": "lite",
        "interactive_mode": False,
        "share_visibility": "private",
        "clear_connectors": True,
        "locale": "it",
        "title": "FangBridge shadow PUBLIC",
    }


class CreditLedger:
    """Ledger JSONL fuori repo 700/600; riserva pessimistica del cap."""

    def __init__(self, directory: Path | None = None) -> None:
        self.dir = directory or state_dir()
        self.path = self.dir / "ledger.jsonl"
        self.lock_path = self.dir / "ledger.lock"

    def _ensure(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        if not self.path.exists():
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT, 0o600)
            os.close(fd)
        os.chmod(self.path, 0o600)

    def records(self) -> list[dict[str, Any]]:
        self._ensure()
        rows: list[dict[str, Any]] = []
        for line in self.path.read_text(errors="ignore").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    @staticmethod
    def _effective(row: dict[str, Any]) -> int:
        usage = row.get("credit_usage")
        return int(usage) if isinstance(usage, int) else int(row["credit_cap"])

    def usage_totals(self, now: datetime | None = None) -> dict[str, int]:
        now = now or datetime.now(UTC)
        daily = monthly = 0
        for row in self.records():
            created = str(row.get("created_at", ""))
            if created[:7] == now.strftime("%Y-%m"):
                monthly += self._effective(row)
            if created[:10] == now.strftime("%Y-%m-%d"):
                daily += self._effective(row)
        return {"daily_reserved_or_used": daily,
                "monthly_reserved_or_used": monthly}

    def reserve(self, prompt: str, credit_cap: int,
                config: ManusConfig) -> dict[str, Any]:
        self._ensure()
        with open(self.lock_path, "a+", encoding="utf-8") as lock:
            os.chmod(self.lock_path, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            totals = self.usage_totals()
            if totals["daily_reserved_or_used"] + credit_cap > config.daily_credit_cap:
                raise ManusGateError("cap crediti giornaliero locale superato")
            if totals["monthly_reserved_or_used"] + credit_cap > config.monthly_credit_cap:
                raise ManusGateError("cap crediti mensile locale superato")
            row = {
                "id": uuid.uuid4().hex,
                "created_at": datetime.now(UTC).isoformat(),
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "prompt_chars": len(prompt),
                "data_class": "public",
                "credit_cap": credit_cap,
                "credit_usage": None,
                "status": "reserved",
                "task_id": None,
            }
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
            os.chmod(self.path, 0o600)
            return row

    def update(self, record_id: str, **fields: Any) -> dict[str, Any]:
        self._ensure()
        with open(self.lock_path, "a+", encoding="utf-8") as lock:
            os.chmod(self.lock_path, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            rows = self.records()
            found: dict[str, Any] | None = None
            for row in rows:
                if row.get("id") == record_id:
                    row.update(fields)
                    found = row
            if found is None:
                raise ManusGateError("record ledger assente")
            tmp = self.path.with_suffix(".jsonl.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                for row in rows:
                    os.write(fd, (json.dumps(row, sort_keys=True) + "\n").encode())
            finally:
                os.close(fd)
            os.chmod(tmp, 0o600)
            tmp.replace(self.path)
            os.chmod(self.path, 0o600)
            return found


def _unwrap(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("ok") is False or payload.get("error"):
        err = payload.get("error") or {}
        code = err.get("code") if isinstance(err, dict) else "error"
        raise ManusGateError(f"Manus API error: {code}")
    return payload


def extract_assistant_text(payload: dict[str, Any]) -> str:
    """Estrae solo testo assistant, cappato; allegati/link non fidati."""
    data = payload.get("data") or payload.get("messages") or []
    texts: list[str] = []
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            msg = item.get("assistant_message") or {}
            if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                texts.append(msg["content"])
            elif item.get("role") == "assistant" and isinstance(
                    item.get("content"), str):
                texts.append(item["content"])
    return "\n\n".join(texts)[-MAX_OUTPUT_CHARS:]


def run_task(prompt: str, transport: Transport, *, data_class: str = "public",
             credit_cap: int = DEFAULT_CREDIT_CAP, operator_ok: bool = False,
             free_balance_confirmed: bool = False,
             config: ManusConfig | None = None,
             ledger: CreditLedger | None = None,
             sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Crea un task, polla detail/messages, stop oltre cap.

    Timeout/errore ambiguo in create = outcome_unknown, mai retry cieco:
    il task potrebbe esistere e consumare crediti.
    """
    cfg = config or ManusConfig()
    validate_task(prompt, data_class=data_class, credit_cap=credit_cap,
                  operator_ok=operator_ok,
                  free_balance_confirmed=free_balance_confirmed)
    led = ledger or CreditLedger()
    record = led.reserve(prompt, credit_cap, cfg)
    try:
        created = _unwrap(transport("POST", "/v2/task.create",
                                    build_create_body(prompt)))
    except Exception as exc:
        led.update(record["id"], status="outcome_unknown",
                   error=f"{type(exc).__name__}: {exc}"[:200])
        return {"ok": False, "status": "outcome_unknown", "retry": False,
                "record_id": record["id"], "credit_cap": credit_cap,
                "error": f"{type(exc).__name__}: {exc}"[:200]}
    task_id = str(created.get("task_id") or "")
    if not task_id:
        led.update(record["id"], status="outcome_unknown",
                   error="task_id assente in risposta")
        return {"ok": False, "status": "outcome_unknown", "retry": False,
                "record_id": record["id"], "credit_cap": credit_cap}
    led.update(record["id"], status="running", task_id=task_id)
    deadline = time.monotonic() + cfg.deadline_s
    detail: dict[str, Any] = {}
    while True:
        detail = _unwrap(transport(
            "GET", "/v2/task.detail?" + urllib.parse.urlencode(
                {"task_id": task_id}), None))
        task = detail.get("task") or {}
        usage = task.get("credit_usage")
        if isinstance(usage, int) and usage > credit_cap:
            try:
                transport("POST", "/v2/task.stop", {"task_id": task_id})
                stop = "requested"
            except Exception:
                stop = "failed"
            led.update(record["id"], status="cap_exceeded",
                       credit_usage=usage)
            return {"ok": False, "status": "cap_exceeded", "task_id": task_id,
                    "credit_usage": usage, "credit_cap": credit_cap,
                    "stop": stop, "output_untrusted": True}
        state = str(task.get("status") or "unknown")
        if state in {"stopped", "waiting", "error", "deleted"}:
            break
        if time.monotonic() >= deadline:
            led.update(record["id"], status="deadline",
                       credit_usage=usage if isinstance(usage, int) else None)
            return {"ok": False, "status": "deadline", "task_id": task_id,
                    "credit_usage": usage, "credit_cap": credit_cap,
                    "retry": False, "output_untrusted": True}
        sleep(cfg.poll_s)
    task = detail.get("task") or {}
    usage = task.get("credit_usage")
    messages = _unwrap(transport(
        "GET", "/v2/task.listMessages?" + urllib.parse.urlencode(
            {"task_id": task_id, "order": "asc", "limit": 50}), None))
    led.update(record["id"], status=str(task.get("status") or "unknown"),
               credit_usage=usage if isinstance(usage, int) else None)
    return {
        "ok": task.get("status") == "stopped",
        "status": task.get("status"),
        "task_id": task_id,
        "task_url": task.get("task_url") or created.get("task_url"),
        "agent_profile": task.get("agent_profile"),
        "credit_usage": usage,
        "credit_cap": credit_cap,
        "output": extract_assistant_text(messages),
        "output_untrusted": True,
        "verification_required": True,
    }


def live_transport(api_key: str, timeout: float = 30.0) -> Transport:
    def call(method: str, path: str,
             body: dict[str, Any] | None) -> dict[str, Any]:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            BASE_URL + path, data=data, method=method,
            headers={"Content-Type": "application/json",
                     "x-manus-api-key": api_key,
                     "User-Agent": "FangBridge-Manus-Shadow/1"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode(errors="ignore")[:500]
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"ok": False, "error": {"code": f"http_{exc.code}"}}
            return payload
    return call


def mock_eval() -> dict[str, Any]:
    """Eval deterministica senza rete/crediti: gate, cap, output."""
    import tempfile
    calls: list[str] = []

    def transport(method: str, path: str,
                  body: dict[str, Any] | None) -> dict[str, Any]:
        calls.append(path.split("?")[0])
        if path.startswith("/v2/task.create"):
            assert body is not None
            assert body["agent_profile"] == "lite"
            assert body["clear_connectors"] is True
            assert body["share_visibility"] == "private"
            return {"ok": True, "task_id": "mock-task",
                    "task_url": "https://manus.im/app/mock-task"}
        if path.startswith("/v2/task.detail"):
            return {"ok": True, "task": {"id": "mock-task",
                    "status": "stopped", "credit_usage": 7,
                    "agent_profile": "lite"}}
        if path.startswith("/v2/task.listMessages"):
            return {"ok": True, "data": [{"assistant_message": {
                "content": "Risultato pubblico mock; verificare fonti."}}]}
        raise AssertionError(path)

    with tempfile.TemporaryDirectory() as tmp:
        ledger = CreditLedger(Path(tmp))
        out = run_task("Ricerca pubblica mock", transport,
                       credit_cap=100, operator_ok=True,
                       free_balance_confirmed=True, ledger=ledger,
                       sleep=lambda _s: None)
        totals = ledger.usage_totals()
    gates = 0
    for data_class, operator_ok, free_ok in (("internal", True, True),
                                           ("public", False, True),
                                           ("public", True, False)):
        try:
            validate_task("x", data_class=data_class, credit_cap=100,
                          operator_ok=operator_ok,
                          free_balance_confirmed=free_ok)
        except ManusGateError:
            gates += 1
    return {"ok": bool(out["ok"] and gates == 3), "mock": True,
            "calls": calls, "credit_usage": out["credit_usage"],
            "ledger_totals": totals, "gates_blocked": gates,
            "output_untrusted": True}
