"""Test offline Fase 54: wrapper Tavily search + Groq Whisper STT.

Nessuna rete: ``urllib.request.urlopen`` è sempre sostituito da mock.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

import pytest
from pytest import MonkeyPatch

from fangbridge.search_stt import (
    GROQ_TRANSCRIPTION_URL,
    TAVILY_SEARCH_URL,
    MissingCredentialError,
    SearchResult,
    SearchSTT,
    TranscriptionResult,
    TransportError,
    sanitize_query,
)


class FakeResponse:
    """Risposta HTTP in-memory per il mock di ``urlopen``."""

    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        return None


def _recording_urlopen(
    payload: dict[str, object],
    captured: list[urllib.request.Request],
) -> Callable[[urllib.request.Request, float], FakeResponse]:
    def _urlopen(req: urllib.request.Request, timeout: float) -> FakeResponse:
        captured.append(req)
        return FakeResponse(payload)

    return _urlopen


def _set_tavily(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tavily-key")


def _set_groq(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "groq-key")


def _clear_keys(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def _failing_urlopen(message: str) -> Callable[[urllib.request.Request, float], Any]:
    def _urlopen(req: urllib.request.Request, timeout: float) -> Any:
        raise AssertionError(message)

    return _urlopen


def test_sanitize_query_strips_controls_and_collapses() -> None:
    assert sanitize_query("  hello \x00 world \t\n ") == "hello world"


def test_sanitize_query_truncates() -> None:
    assert len(sanitize_query("x" * 1000)) == 400


def test_search_fails_closed_without_key(monkeypatch: MonkeyPatch) -> None:
    _clear_keys(monkeypatch)
    monkeypatch.setattr(
        "fangbridge.search_stt.urllib.request.urlopen",
        _failing_urlopen("rete chiamata senza chiave"),
    )
    with pytest.raises(MissingCredentialError):
        SearchSTT().search("query")


def test_transcribe_fails_closed_without_key(monkeypatch: MonkeyPatch) -> None:
    _clear_keys(monkeypatch)
    monkeypatch.setattr(
        "fangbridge.search_stt.urllib.request.urlopen",
        _failing_urlopen("rete chiamata senza chiave"),
    )
    with pytest.raises(MissingCredentialError):
        SearchSTT().transcribe(b"\x00\x01")


def test_search_returns_normalized_result(monkeypatch: MonkeyPatch) -> None:
    _set_tavily(monkeypatch)
    captured: list[urllib.request.Request] = []
    monkeypatch.setattr(
        "fangbridge.search_stt.urllib.request.urlopen",
        _recording_urlopen(
            {"answer": "risposta", "results": [{"title": "a"}, {"title": "b"}]},
            captured,
        ),
    )

    result = SearchSTT().search("  chiave \x01 query ")

    assert isinstance(result, SearchResult)
    assert result.query == "chiave query"
    assert result.answer == "risposta"
    assert len(result.results) == 2
    assert len(captured) == 1
    req = captured[0]
    assert req.full_url == TAVILY_SEARCH_URL
    raw_data = req.data
    assert isinstance(raw_data, bytes)
    body = json.loads(raw_data.decode("utf-8"))
    assert body["query"] == "chiave query"
    assert body["max_results"] == 5
    assert body["api_key"] == "tavily-key"


def test_transcribe_returns_text(monkeypatch: MonkeyPatch) -> None:
    _set_groq(monkeypatch)
    captured: list[urllib.request.Request] = []
    monkeypatch.setattr(
        "fangbridge.search_stt.urllib.request.urlopen",
        _recording_urlopen({"text": "ciao mondo"}, captured),
    )

    result = SearchSTT().transcribe(b"\x00\x01", filename="voce.mp3")

    assert isinstance(result, TranscriptionResult)
    assert result.text == "ciao mondo"
    assert len(captured) == 1
    req = captured[0]
    assert req.full_url == GROQ_TRANSCRIPTION_URL
    assert req.get_header("Authorization") == "Bearer groq-key"
    assert req.get_header("User-Agent") == "curl/8.5.0"
    content_type = req.get_header("Content-type")
    assert isinstance(content_type, str)
    assert "multipart/form-data" in content_type
    raw = req.data
    assert isinstance(raw, bytes)
    assert b'name="file"; filename="voce.mp3"' in raw
    assert b'name="model"' in raw
    assert b"whisper-large-v3-turbo" in raw


def test_search_transport_error(monkeypatch: MonkeyPatch) -> None:
    _set_tavily(monkeypatch)

    def _boom(req: urllib.request.Request, timeout: float) -> Any:
        raise urllib.error.URLError("down")

    monkeypatch.setattr("fangbridge.search_stt.urllib.request.urlopen", _boom)
    with pytest.raises(TransportError):
        SearchSTT().search("query")


def test_search_timeout(monkeypatch: MonkeyPatch) -> None:
    _set_tavily(monkeypatch)

    def _timeout(req: urllib.request.Request, timeout: float) -> Any:
        raise TimeoutError()

    monkeypatch.setattr("fangbridge.search_stt.urllib.request.urlopen", _timeout)
    with pytest.raises(TransportError):
        SearchSTT().search("query")


def test_transcribe_empty_audio(monkeypatch: MonkeyPatch) -> None:
    _set_groq(monkeypatch)
    with pytest.raises(ValueError):
        SearchSTT().transcribe(b"")


def test_search_empty_query(monkeypatch: MonkeyPatch) -> None:
    _set_tavily(monkeypatch)
    with pytest.raises(ValueError):
        SearchSTT().search("\x00\x01")
