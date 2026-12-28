"""Wrapper Tavily search + Groq Whisper STT (Fase 54).

Fail-closed: nessuna chiamata di rete senza chiave env. Le chiavi non sono
mai loggate né restituite. I test girano offline via mock di ``urlopen``.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MODEL = "whisper-large-v3-turbo"
MAX_QUERY_CHARS = 400
# UA CLI: l'UA di default di urllib viene respinto da Cloudflare (error 1010)
# su Groq/OpenRouter/Context7 — stesso fix documentato in free_pool/pool.py.
_USER_AGENT = "curl/8.5.0"

__all__ = [
    "BridgeError",
    "MissingCredentialError",
    "TransportError",
    "SearchResult",
    "TranscriptionResult",
    "SearchSTT",
    "sanitize_query",
]


class BridgeError(Exception):
    """Errore base del wrapper search/STT."""


class MissingCredentialError(BridgeError):
    """Chiave env mancante: il wrapper fallisce chiuso senza toccare la rete."""


class TransportError(BridgeError):
    """Errore HTTP o di trasporto verso il provider."""


@dataclass(frozen=True)
class SearchResult:
    """Esito normalizzato di una ricerca Tavily."""

    query: str
    answer: str | None
    results: tuple[dict[str, Any], ...]

    @classmethod
    def from_payload(cls, query: str, payload: dict[str, Any]) -> SearchResult:
        raw = payload.get("results", [])
        items: list[dict[str, Any]] = []
        if isinstance(raw, list):
            for entry in raw:
                if isinstance(entry, dict):
                    items.append(dict(entry))
        answer = payload.get("answer")
        return cls(
            query=query,
            answer=str(answer) if isinstance(answer, str) else None,
            results=tuple(items),
        )


@dataclass(frozen=True)
class TranscriptionResult:
    """Testo trascritto da Groq Whisper."""

    text: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> TranscriptionResult:
        text = payload.get("text", "")
        return cls(text=str(text))


def sanitize_query(query: str) -> str:
    """Normalizza la query: rimuove caratteri non stampabili, collassa spazi, tronca."""
    printable = "".join(ch for ch in query if ch.isprintable())
    collapsed = " ".join(printable.split())
    return collapsed[:MAX_QUERY_CHARS]


def _sanitize_field(value: str) -> str:
    """Rimuove caratteri di controllo e CR/LF (anti header/multipart injection)."""
    return "".join(ch for ch in value if ch.isprintable() and ch not in ("\r", "\n"))


def _sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename)
    cleaned = _sanitize_field(base)
    return cleaned or "audio"


def _require_key(provided: str | None, env_name: str) -> str:
    value = provided if provided is not None else os.environ.get(env_name)
    if not value:
        raise MissingCredentialError(f"chiave env mancante: {env_name}")
    return value.strip()


def _multipart_body(
    boundary: str,
    *,
    audio: bytes,
    filename: str,
    model: str,
    language: str | None,
) -> bytes:
    parts: list[bytes] = []
    parts.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
    )
    parts.append(audio)
    parts.append(b"\r\n")
    parts.append(
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="model"\r\n\r\n'
            f"{model}\r\n"
        ).encode()
    )
    if language is not None:
        parts.append(
            (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="language"\r\n\r\n'
                f"{language}\r\n"
            ).encode()
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts)


class SearchSTT:
    """Wrapper pubblico: ricerca Tavily + STT Groq Whisper, fail-closed."""

    def __init__(
        self,
        tavily_api_key: str | None = None,
        groq_api_key: str | None = None,
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> None:
        self._tavily_key = tavily_api_key
        self._groq_key = groq_api_key
        self.timeout_s = timeout_s

    def _tavily_secret(self) -> str:
        return _require_key(self._tavily_key, "TAVILY_API_KEY")

    def _groq_secret(self) -> str:
        return _require_key(self._groq_key, "GROQ_API_KEY")

    def _post_json(self, req: urllib.request.Request) -> dict[str, Any]:
        req.headers["User-Agent"] = _USER_AGENT
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                data = resp.read()
        except urllib.error.HTTPError as exc:
            raise TransportError(f"HTTP {exc.code}") from exc
        except TimeoutError as exc:
            raise TransportError("timeout") from exc
        except urllib.error.URLError as exc:
            raise TransportError(f"rete: {exc.reason}") from exc
        try:
            decoded: Any = json.loads(data)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise TransportError("risposta non-JSON") from exc
        if not isinstance(decoded, dict):
            raise TransportError("payload non-oggetto")
        return {str(key): value for key, value in decoded.items()}

    def search(self, query: str, *, max_results: int = 5) -> SearchResult:
        key = self._tavily_secret()
        clean = sanitize_query(query)
        if not clean:
            raise ValueError("query vuota dopo sanitizzazione")
        body = json.dumps(
            {"api_key": key, "query": clean, "max_results": max_results}
        ).encode()
        req = urllib.request.Request(
            TAVILY_SEARCH_URL,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        payload = self._post_json(req)
        return SearchResult.from_payload(clean, payload)

    def transcribe(
        self,
        audio: bytes,
        *,
        filename: str = "audio.mp3",
        model: str = DEFAULT_MODEL,
        language: str | None = None,
    ) -> TranscriptionResult:
        key = self._groq_secret()
        if not audio:
            raise ValueError("audio vuoto")
        safe_filename = _sanitize_filename(filename)
        safe_model = _sanitize_field(model) or DEFAULT_MODEL
        safe_language = _sanitize_field(language) if language is not None else None
        boundary = uuid.uuid4().hex
        body = _multipart_body(
            boundary,
            audio=audio,
            filename=safe_filename,
            model=safe_model,
            language=safe_language,
        )
        req = urllib.request.Request(
            GROQ_TRANSCRIPTION_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        payload = self._post_json(req)
        return TranscriptionResult.from_payload(payload)
