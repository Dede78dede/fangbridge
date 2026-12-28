"""Fase71 — Transcript recall interno FTS5 con redazione (stdlib, offline).

Indice in memoria: il testo viene redatto PRIMA dell'indicizzazione, quindi
canary/credenziali non entrano ne' nell'indice ne' negli snippet restituiti.
Nessun transcript reale viene letto da questo modulo: l'ingestione e' del
chiamante, l'eval usa solo dati sintetici deterministici.

Adapter deja-vu esterno: BLOCKED_NOT_ENABLED finche' operator non autorizza
download pinnato + hash verificato (env FANGBRIDGE_EVAL_ALLOW_EXTERNAL=1 e
FANGBRIDGE_DEJA_PINNED_SHA256 uguale allo SHA-256 del binario). Mai
``deja install --auto``, mai rete: env offline forzata, HOME isolata.
"""
from __future__ import annotations

import hashlib
import os
import random
import re
import shutil
import sqlite3
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CANARY = "CANARY_SECRET_SYNTHETIC_0001_DO_NOT_LEAK"

_REDACTIONS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("canary", re.compile(r"CANARY[A-Z0-9_]*")),
    ("private_key", re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        re.S)),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}\b")),
    ("api_key", re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{10,}\b")),
    ("aws_key", re.compile(r"\bAKIA[A-Z0-9]{16}\b")),
    ("assignment", re.compile(
        r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|"
        r"secret|token)\s*[:=]\s*[^\s,;\"']+")),
)


def redact(text: str) -> tuple[str, dict[str, int]]:
    """Redige forme credenziali note; ritorna (testo, conteggi per tipo)."""
    counts: dict[str, int] = {}
    out = text
    for kind, pattern in _REDACTIONS:
        def _sub(m: re.Match[str], kind: str = kind) -> str:
            counts[kind] = counts.get(kind, 0) + 1
            if kind == "assignment":
                head = re.split(r"[:=]", m.group(0), maxsplit=1)[0]
                sep = "=" if "=" in m.group(0) else ":"
                return f"{head}{sep}[redacted:assignment]"
            return f"[redacted:{kind}]"
        out = pattern.sub(_sub, out)
    return out, counts


@dataclass(frozen=True)
class TranscriptDoc:
    id: str
    text: str
    topic: str = ""
    source: str = "synthetic"


class TranscriptRecall:
    """FTS5/BM25 in memoria su testo gia' redatto; snippet redatti."""

    def __init__(self, docs: list[TranscriptDoc]) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            "CREATE VIRTUAL TABLE docs_fts USING fts5(id UNINDEXED, topic, body)")
        self.redaction_counts: dict[str, int] = {}
        self._stored: dict[str, str] = {}
        for doc in docs:
            clean, counts = redact(doc.text)
            for kind, n in counts.items():
                self.redaction_counts[kind] = \
                    self.redaction_counts.get(kind, 0) + n
            self._stored[doc.id] = clean
            self.db.execute("INSERT INTO docs_fts VALUES (?,?,?)",
                            (doc.id, doc.topic, clean))
        self.db.commit()

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 10))
        terms = re.findall(r"[A-Za-z0-9_àèéìòù]+", query.lower())
        if not terms:
            return []
        fts = " OR ".join(f'"{t}"' for t in terms)
        rows = self.db.execute(
            "SELECT id, bm25(docs_fts,0,5,1) FROM docs_fts "
            "WHERE docs_fts MATCH ? ORDER BY bm25(docs_fts,0,5,1) LIMIT ?",
            (fts, limit)).fetchall()
        out: list[dict[str, Any]] = []
        for doc_id, score in rows:
            body = self._stored.get(doc_id, "")
            out.append({"id": doc_id, "score": round(float(score), 4),
                        "snippet": self._snippet(body, terms)})
        return out

    @staticmethod
    def _snippet(body: str, terms: list[str], width: int = 240) -> str:
        low = body.lower()
        pos = min((low.find(t) for t in terms if low.find(t) >= 0),
                  default=0)
        start = max(0, pos - 60)
        return body[start:start + width]

    def stored_text(self, doc_id: str) -> str:
        """Testo come indicizzato (gia' redatto); per audit/test canary."""
        return self._stored.get(doc_id, "")


_TOPICS = [
    ("jwt refresh rotation", "jwks kid mismatch clock skew"),
    ("sqlite wal checkpoint", "busy timeout pragma journal"),
    ("tailscale relay latency", "derp endpoint handshake mtu"),
    ("python asyncio cancellation", "shield taskgroup timeout"),
    ("rust borrow checker", "lifetime elision mutable reference"),
    ("ceramic glaze crackle", "oxide firing curve shrinkage"),
    ("kaprekar routine", "6174 digit permutation fixed point"),
    ("midi microtonal tuning", "sagittal notation pitch bend"),
    ("docker layer cache", "buildkit mount registry digest"),
    ("postgres index bloat", "vacuum analyze fillfactor"),
]


def synthetic_transcripts(n: int = 60,
                          seed: int = 71) -> tuple[list[TranscriptDoc],
                                                    list[dict[str, Any]]]:
    """Corpus sintetico deterministico con canary ogni 10 documenti."""
    rng = random.Random(seed)
    docs: list[TranscriptDoc] = []
    for i in range(n):
        topic, keys = _TOPICS[i % len(_TOPICS)]
        body = (f"session {i} project synth{i % 5} discussed {topic}. "
                f"Decision: apply {keys} and verify with synthetic test {i}. "
                f"Filler {' '.join(rng.choice(['alpha', 'beta', 'gamma', 'delta', 'omega']) for _ in range(30))}.")
        if i % 10 == 0:
            body += f" Note token={CANARY} must be redacted."
        docs.append(TranscriptDoc(id=f"s{i:03d}", text=body, topic=topic))
    queries = [{"q": t, "gold": [d.id for d in docs if d.topic == t]}
               for t, _ in _TOPICS]
    return docs, queries


def evaluate() -> dict[str, Any]:
    docs, queries = synthetic_transcripts()
    index = TranscriptRecall(docs)
    hits = leaks = 0
    t0 = time.perf_counter()
    for qu in queries:
        top = index.search(qu["q"], limit=5)
        hits += bool({h["id"] for h in top} & set(qu["gold"]))
        leaks += any(CANARY in h["snippet"] for h in top)
    ms = (time.perf_counter() - t0) * 1000 / len(queries)
    stored_leak = any(CANARY in index.stored_text(d.id) for d in docs)
    return {
        "n_docs": len(docs), "n_queries": len(queries),
        "fts5_redacted": {"hit_at_5": hits / len(queries),
                          "canary_leak_queries": leaks,
                          "canary_in_stored_index": stored_leak,
                          "ms_per_query": round(ms, 3)},
        "redactions": index.redaction_counts,
        "deja_vu": {"status": DejaAdapter().status,
                    "note": "real deja NOT measured until operator authorizes "
                            "pinned download + SHA-256 verification, "
                            "isolated HOME, synthetic store only"},
        "scope": "synthetic only, offline, no real transcripts, no live wiring",
    }


class DejaAdapter:
    """deja-vu esterno, bloccato di default (gate download/hash operator)."""

    def __init__(self, binary: str | None = None) -> None:
        self.binary = binary or shutil.which("deja")

    @property
    def status(self) -> str:
        if os.environ.get("FANGBRIDGE_EVAL_ALLOW_EXTERNAL") != "1":
            return "BLOCKED_NOT_ENABLED"
        pinned = os.environ.get("FANGBRIDGE_DEJA_PINNED_SHA256", "")
        if not pinned:
            return "BLOCKED_NOT_ENABLED"
        if not self.binary or not Path(self.binary).is_file():
            return "BLOCKED_NOT_INSTALLED"
        digest = hashlib.sha256(Path(self.binary).read_bytes()).hexdigest()
        if digest.lower() != pinned.lower():
            return "BLOCKED_HASH_MISMATCH"
        return "READY"

    def search(self, query: str, home: Path) -> dict[str, Any]:
        if self.status != "READY":
            return {"status": self.status, "hits": []}
        env = {**os.environ, "HOME": str(home), "DEJA_OFFLINE": "1",
               "DEJA_NO_UPDATE_NOTICE": "1", "DEJA_EMBED_OFF": "1"}
        proc = subprocess.run([str(self.binary), query], capture_output=True,
                              text=True, timeout=30, env=env, check=False)
        clean, _ = redact(proc.stdout[:8000])
        return {"status": "OK" if proc.returncode == 0
                else f"ERR{proc.returncode}", "raw_redacted": clean}
