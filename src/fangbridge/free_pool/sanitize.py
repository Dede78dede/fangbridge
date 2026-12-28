"""Sanitizzazione `internal` (§5.7) prima di qualsiasi invio verso provider free.

Pipeline: rimozione pattern sensibili (chiavi, token, password, header
Authorization, credenziali in URL, IP privati, email), troncamento al budget
token, rilevamento marcatori sospetti residui. Il canarino di Fase 37 verifica
che stringhe segrete finte non sopravvivano nel payload in uscita.
"""
from __future__ import annotations

import re

REDACTED = "[redacted]"

# Allineati ai pattern di fangbridge.utils.fang_log (Fase 37): stessa tassonomia
# di segreti, applicata qui al payload (non al log).
_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{8,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@"),          # credenziali in URL
    re.compile(r"(?i)\bAuthorization\s*:\s*[^\s]+"),             # header Authorization
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),                  # IP (privati inclusi)
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),  # email
)

# Marcatori che, se ancora presenti dopo la sanitizzazione, impongono il salto.
_SUSPICIOUS_RE = re.compile(
    r"(?i)(sk-(?:proj-)?[A-Za-z0-9_\-]{8,}|bearer\s+[A-Za-z0-9._\-]{8,}|"
    r"gh[pousr]_[A-Za-z0-9]{8,}|github_pat_|AKIA[0-9A-Z]{8,}|xox[baprs]-|"
    r"eyJ[A-Za-z0-9_\-]{10,}\.|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)


def sanitize_internal(text: str, max_chars: int = 6000) -> str:
    """Ripulisce `text` dai pattern sensibili e tronca a `max_chars`.

    Non solleva mai: restituisce il testo ripulito. Il controllo dei marcatori
    sospetti residui è separato (vedi `has_suspicious_markers`).
    """
    out = text
    for pat in _PATTERNS:
        out = pat.sub(REDACTED, out)
    if len(out) > max_chars:
        out = out[:max_chars] + "…"
    return out


def has_suspicious_markers(text: str) -> bool:
    """True se dopo la sanitizzazione restano marcatori sospetti (§5.7.3)."""
    return bool(_SUSPICIOUS_RE.search(text))


def sanitize_messages(messages: tuple[dict[str, str], ...],
                      max_chars: int = 6000) -> tuple[tuple[dict[str, str], ...], bool]:
    """Sanitizza i `content` dei messaggi. Ritorna (messaggi, blocked).

    `blocked=True` se un contenuto conserva marcatori sospetti: il caller deve
    declassare a salto e non inviare.
    """
    out: list[dict[str, str]] = []
    blocked = False
    for m in messages:
        content = m.get("content", "")
        clean = sanitize_internal(content, max_chars=max_chars)
        if has_suspicious_markers(clean):
            blocked = True
        out.append({**m, "content": clean})
    return tuple(out), blocked
