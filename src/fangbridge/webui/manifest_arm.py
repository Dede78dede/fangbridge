"""Fase255 WebUI W2: manifest deterministico + arm/disarm INERTE.

Solo PC, loopback, token esistente (gate operator W1 Fase242, W2 ora):
- ``GET /api/manifest``: JSON deterministico <=2048 byte, hash SHA-256
  del payload canonico, conteggi catalogo/componenti, regole, max 3
  card SENZA campo command. Legge solo i due JSON di config gia'
  esistenti: nessun import Atlas, nessun subprocess, nessuna scrittura
  cache/disco, nessuno stato volatile (niente timestamp/uptime/arm:
  a parita' di config i byte sono identici).
- arm/disarm: stato SOLO in memoria di processo, TTL default 60s
  max 120s, ``enabled_actions`` sempre ``[]``: armare non abilita
  nulla, non chiama broker, non crea approvazioni, non scrive file.
  Alla scadenza o allo spegnimento torna disarmato da solo.
Il legacy ``webui/server.py`` resta excluded e non importato.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

MANIFEST_MAX_BYTES = 2048
ARM_DEFAULT_TTL_S = 60
ARM_MAX_TTL_S = 120
ARM_RATE_LIMIT = 10
ARM_RATE_WINDOW_S = 60.0

_STATES = ("live", "shadow", "opt_in", "blocked", "excluded")
_RULES = [
    "solo-pc-loopback-127.0.0.1",
    "token-esistente-richiesto",
    "legacy-webui-excluded-non-importato",
    "manifest-max-3-card-senza-comandi",
    "arm-inerte-enabled-actions-vuote",
    "arm-ttl-default-60-max-120-secondi",
    "nessun-broker-nessuna-esecuzione",
    "zero-scritture-stato-in-memoria",
    "nessun-residente-avvio-manuale-opt-in",
]


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _counts(items: list[Any]) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for item in items:
        state = item.get("state") if isinstance(item, dict) else None
        counter[state if state in _STATES else "other"] += 1
    return {state: counter[state] for state in (*_STATES, "other")
            if counter[state]}


def _trunc(value: Any, limit: int) -> str:
    text = "" if value is None else str(value)
    text = " ".join(text.split())
    return text[:limit]


def _cards(entries: list[Any], states: dict[Any, Any],
           query: str) -> list[dict[str, Any]]:
    terms = [t for t in re.split(r"\W+", query.lower()) if t]
    scored: list[tuple[int, str, dict[str, Any]]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        state = states.get(entry.get("id"), entry.get("state"))
        if state in ("excluded", "blocked"):
            continue  # mai suggeriti (stessa regola W1/catalogo)
        hay = " ".join([
            str(entry.get("id", "")), str(entry.get("when", "")),
            str(entry.get("kind", "")),
            " ".join(entry.get("tags", []) or [])]).lower()
        score = sum(1 for t in terms if t in hay)
        if terms and score == 0:
            continue
        if not terms and state != "live":
            continue
        # Allowlist stretta: command e ogni altro campo restano fuori.
        card: dict[str, Any] = {
            "id": _trunc(entry.get("id"), 48),
            "kind": _trunc(entry.get("kind"), 24),
            "state": _trunc(state, 16),
            "when": _trunc(entry.get("when"), 96),
            "cost": _trunc(entry.get("cost"), 24),
            "ram_mb": entry.get("ram_mb")
            if isinstance(entry.get("ram_mb"), (int, float))
            and not isinstance(entry.get("ram_mb"), bool) else None,
            "doc": _trunc(entry.get("doc"), 64),
            "gate": _trunc(entry.get("gate"), 64),
        }
        scored.append((score, card["id"], card))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [card for _, _, card in scored[:3]]


def _canonical(payload: dict[str, Any]) -> bytes:
    # <>& escapati come \uXXXX: JSON valido, mai markup eseguibile
    # anche se il manifest venisse incollato in una pagina HTML.
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)
    text = (text.replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))
    return text.encode("utf-8")


def build_manifest(root: Path, query: str = "") -> bytes:
    """Manifest W2 deterministico, garantito <= MANIFEST_MAX_BYTES."""
    catalog = _load_json(Path(root) / "config/tool-catalog.json")
    components_doc = _load_json(
        Path(root) / "config/component-state.json")
    entries = catalog.get("entries", [])
    components = components_doc.get("components", [])
    if not isinstance(entries, list):
        entries = []
    if not isinstance(components, list):
        components = []
    states = {c.get("id"): c.get("state") for c in components
              if isinstance(c, dict)}
    cards = _cards(entries, states, query[:200])
    while True:
        payload: dict[str, Any] = {
            "schema": "fangbridge.webui-manifest/1",
            "mode": "w2-manifest-arm-inert",
            "bind": "127.0.0.1",
            "legacy_webui": "excluded",
            "counts": {
                "catalog_total": len(entries),
                "catalog_by_state": _counts(entries),
                "components_total": len(components),
                "components_by_state": _counts(components),
            },
            "rules": list(_RULES),
            "arm": {
                "inert": True,
                "ttl_default_s": ARM_DEFAULT_TTL_S,
                "ttl_max_s": ARM_MAX_TTL_S,
                "enabled_actions": [],
            },
            "cards": cards,
        }
        payload["manifest_hash"] = hashlib.sha256(
            _canonical(payload)).hexdigest()
        body = _canonical(payload)
        if len(body) <= MANIFEST_MAX_BYTES or not cards:
            return body
        cards = cards[:-1]  # tetto byte duro: mai oltre 2048


def validate_ttl(value: Any) -> int:
    """TTL arm: default 60, intero 1..120; altro = ValueError (400)."""
    if value is None:
        return ARM_DEFAULT_TTL_S
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("ttl_s deve essere un intero")
    if not 1 <= value <= ARM_MAX_TTL_S:
        raise ValueError(
            f"ttl_s deve essere 1..{ARM_MAX_TTL_S}")
    return value


class ArmState:
    """Arm inerte in memoria: CSRF synchronizer + rate-limit + TTL.

    Nessuna persistenza, nessuna azione abilitata, nessun broker:
    ``enabled_actions`` e' ``[]`` per costruzione in ogni stato.
    """

    def __init__(self,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._armed_until: float | None = None
        self._ttl_s: int | None = None
        self.csrf_token = secrets.token_urlsafe(32)
        self._attempts: deque[float] = deque()

    def csrf_ok(self, presented: str | None) -> bool:
        if not presented:
            return False
        return hmac.compare_digest(presented, self.csrf_token)

    def rate_ok(self) -> tuple[bool, int]:
        """Max ARM_RATE_LIMIT POST arm/disarm per finestra; 429 oltre."""
        now = self._clock()
        with self._lock:
            while (self._attempts
                   and now - self._attempts[0] >= ARM_RATE_WINDOW_S):
                self._attempts.popleft()
            if len(self._attempts) >= ARM_RATE_LIMIT:
                retry = int(ARM_RATE_WINDOW_S
                            - (now - self._attempts[0])) + 1
                return False, max(retry, 1)
            self._attempts.append(now)
            return True, 0

    def _status_locked(self) -> dict[str, Any]:
        now = self._clock()
        if self._armed_until is not None and now >= self._armed_until:
            self._armed_until = None
            self._ttl_s = None
        armed = self._armed_until is not None
        return {
            "armed": armed,
            "inert": True,
            "enabled_actions": [],
            "ttl_s": self._ttl_s if armed else None,
            "expires_in_s": (round(self._armed_until - now, 3)
                             if armed and self._armed_until else None),
        }

    def status(self) -> dict[str, Any]:
        with self._lock:
            return self._status_locked()

    def arm(self, ttl_s: int) -> tuple[bool, dict[str, Any]]:
        """(True, status) se armato ora; (False, status) se gia' armato."""
        with self._lock:
            current = self._status_locked()
            if current["armed"]:
                return False, current
            self._ttl_s = ttl_s
            self._armed_until = self._clock() + ttl_s
            return True, self._status_locked()

    def disarm(self) -> dict[str, Any]:
        with self._lock:
            self._armed_until = None
            self._ttl_s = None
            return self._status_locked()
