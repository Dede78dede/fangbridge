"""Fase65 — proxy locale OpenAI-compatibile shadow (stdlib, on-demand).

Shadow only: bind loopback, PUBLIC only, provider free da config/free-pool.toml.
Nessun default CodeWhale cambiato, nessun daemon residente: il processo vive
solo finche' lo script CLI resta attivo. Segreti: solo nomi env del provider
selezionato, mai loggati. Ledger: metadati senza prompt/contenuti.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import time
import tomllib
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ENV_ALIASES = {"CLOUDFLARE_API_TOKEN": "CLOUDFLARE_API_KEY"}
USER_AGENT = "curl/8.5.0"
# Transport(provider, payload, timeout) -> (status, headers, body_iterable)
Transport = Callable[[dict[str, Any], dict[str, Any], float], tuple[int, dict[str, str], Iterable[bytes]]]


class OutcomeUnknown(Exception):
    """Upstream may have processed request; never retry/fallback automatically."""


@dataclass
class ProxyResult:
    status: int
    headers: dict[str, str]
    body: Iterable[bytes]
    provider: str = ""
    outcome: str = "unknown"
    replay: bool = False


class Ledger:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or Path.home() / ".local/state/fangbridge/proxy-shadow-ledger.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS calls (id TEXT, ts REAL, alias TEXT, provider TEXT,"
            " model TEXT, data_class TEXT, status INTEGER, latency_ms INTEGER,"
            " tokens_in INTEGER, tokens_out INTEGER, outcome TEXT, idempotency_hash TEXT)")
        self.db.commit()
        with contextlib.suppress(OSError):
            os.chmod(self.path, 0o600)  # best-effort, ledger gia creato

    def record(self, **kw: Any) -> None:
        cols = ["id", "ts", "alias", "provider", "model", "data_class", "status",
                "latency_ms", "tokens_in", "tokens_out", "outcome", "idempotency_hash"]
        self.db.execute(
            f"INSERT INTO calls ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [kw.get(c) for c in cols])
        self.db.commit()


def load_config(path: Path) -> tuple[dict[str, list[str]], dict[str, dict[str, Any]]]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    aliases = {k: list(v.get("providers", [])) for k, v in raw.get("aliases", {}).items()}
    providers = {k: dict(v) for k, v in raw.get("providers", {}).items() if v.get("free")}
    return aliases, providers


def _secret(name: str | None) -> str | None:
    if not name:
        return None
    return os.environ.get(name) or os.environ.get(ENV_ALIASES.get(name, ""))


def http_transport(provider: dict[str, Any], payload: dict[str, Any],
                   timeout: float) -> tuple[int, dict[str, str], Iterable[bytes]]:
    base = str(provider["base_url"])
    if "{ACCOUNT_ID}" in base:
        acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
        if not acct:
            raise OutcomeUnknown("cloudflare account id env missing")  # config, no send
        base = base.replace("{ACCOUNT_ID}", acct)
    body = dict(payload)
    body["model"] = provider["model"]
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT,
                 **({"Authorization": f"Bearer {_secret(provider.get('api_key_env'))}"}
                    if _secret(provider.get("api_key_env")) else {})},
        method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.status, dict(resp.headers.items()), iter(lambda: resp.read(8192), b"")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items() if e.headers else []), iter([e.read()])
    except TimeoutError as e:
        raise OutcomeUnknown("upstream timeout after send") from e
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise OutcomeUnknown("upstream timeout after send") from e
        raise ConnectionError(str(e.reason)) from e


def _err(status: int, kind: str, message: str) -> ProxyResult:
    body = json.dumps({"error": {"type": kind, "message": message,
                                  "code": kind}}).encode()
    return ProxyResult(status, {"Content-Type": "application/json"}, [body], outcome=kind)


class ProxyShadow:
    def __init__(self, aliases: dict[str, list[str]],
                 providers: dict[str, dict[str, Any]],
                 transport: Transport | None = None,
                 ledger: Ledger | None = None, timeout: float = 60.0) -> None:
        self.aliases, self.providers = aliases, providers
        self.transport = transport or http_transport
        self.ledger = ledger
        self.timeout = timeout
        self._idem: dict[str, tuple[int, bytes, float]] = {}

    def models(self) -> dict[str, Any]:
        return {"object": "list", "data": [
            {"id": f"fang/{a}", "object": "model", "owned_by": "fangbridge-shadow"}
            for a in sorted(self.aliases)]}

    def chat(self, payload: dict[str, Any], headers: dict[str, str]) -> ProxyResult:
        dc = headers.get("x-fang-data-class", "").lower()
        if dc != "public":
            return _err(403, "data_class_blocked",
                        "shadow proxy accepts X-Fang-Data-Class: public only")
        model = str(payload.get("model", ""))
        alias = model.removeprefix("fang/")
        if alias not in self.aliases:
            return _err(404, "unknown_alias", f"unknown shadow alias {model!r}")
        if not isinstance(payload.get("messages"), list) or not payload["messages"]:
            return _err(400, "validation", "messages must be a non-empty list")
        stream = bool(payload.get("stream"))
        idem = headers.get("idempotency-key", "")
        idem_hash = hashlib.sha256(idem.encode()).hexdigest()[:16] if idem else ""
        if idem and not stream and idem in self._idem:
            status, body, _ = self._idem[idem]
            return ProxyResult(status, {"Content-Type": "application/json",
                                        "X-Fang-Replay": "1"}, [body],
                               outcome="replay", replay=True)
        last: ProxyResult | None = None
        for name in self.aliases[alias]:
            provider = self.providers.get(name)
            if not provider or provider.get("max_data_class") != "public":
                continue
            t0 = time.time()
            try:
                status, up_headers, chunks = self.transport(
                    {"name": name, **provider}, payload, self.timeout)
            except OutcomeUnknown:
                self._record(alias, name, provider, None, t0, "outcome_unknown", idem_hash)
                return _err(504, "outcome_unknown",
                            "upstream outcome unknown; not retried automatically")
            except ConnectionError:
                self._record(alias, name, provider, None, t0, "transport", idem_hash)
                last = _err(502, "transport", f"{name} transport error")
                continue
            if status in (429, 500, 502, 503, 504):
                # Consume small error body, fallback before any client byte.
                b"".join(chunks)
                self._record(alias, name, provider, status, t0,
                             "rate_limited" if status == 429 else "provider_5xx", idem_hash)
                last = _err(status, "rate_limited" if status == 429 else "provider_5xx",
                            f"{name} HTTP {status}")
                continue
            ctype = up_headers.get("Content-Type", "application/json")
            if stream:
                def gen(chunks: Iterable[bytes] = chunks, name: str = name,
                        provider: dict[str, Any] = provider, status: int = status,
                        t0: float = t0) -> Iterator[bytes]:
                    outcome = "used"
                    try:
                        yield from chunks
                    except (BrokenPipeError, ConnectionResetError):
                        outcome = "client_cancelled"
                        raise
                    finally:
                        self._record(alias, name, provider, status, t0, outcome, idem_hash)
                return ProxyResult(status, {"Content-Type": ctype,
                                            "X-Fang-Provider": name}, gen(),
                                   provider=name, outcome="streaming")
            body = b"".join(chunks)
            tokens_in = tokens_out = None
            try:
                usage = json.loads(body).get("usage", {})
                tokens_in, tokens_out = usage.get("prompt_tokens"), usage.get("completion_tokens")
            except (ValueError, AttributeError):
                tokens_in, tokens_out = None, None  # usage assente
            outcome = "used" if status == 200 else "error"
            self._record(alias, name, provider, status, t0, outcome, idem_hash,
                         tokens_in, tokens_out)
            if idem:
                self._idem[idem] = (status, body, time.time())
            return ProxyResult(status, {"Content-Type": ctype, "X-Fang-Provider": name},
                               [body], provider=name, outcome=outcome)
        return last or _err(503, "no_free_provider", "no eligible free public provider")

    def _record(self, alias: str, name: str, provider: dict[str, Any],
                status: int | None, t0: float, outcome: str, idem_hash: str,
                tokens_in: int | None = None, tokens_out: int | None = None) -> None:
        if self.ledger:
            self.ledger.record(
                id=uuid.uuid4().hex, ts=time.time(), alias=alias, provider=name,
                model=provider.get("model", ""), data_class="public", status=status,
                latency_ms=int((time.time() - t0) * 1000), tokens_in=tokens_in,
                tokens_out=tokens_out, outcome=outcome, idempotency_hash=idem_hash)


def make_server(proxy: ProxyShadow, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def _send(self, result: ProxyResult) -> None:
            try:
                self.send_response(result.status)
                for k, v in result.headers.items():
                    self.send_header(k, v)
                self.end_headers()
                for chunk in result.body:
                    if chunk:
                        self.wfile.write(chunk)
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass  # client cancellation; generator records outcome

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(ProxyResult(200, {"Content-Type": "application/json"},
                                       [b'{"ok":true,"mode":"shadow"}']))
            elif self.path == "/v1/models":
                self._send(ProxyResult(200, {"Content-Type": "application/json"},
                                       [json.dumps(proxy.models()).encode()]))
            else:
                self._send(_err(404, "not_found", self.path))

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/v1/chat/completions":
                self._send(_err(404, "not_found", self.path))
                return
            try:
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            except ValueError:
                self._send(_err(400, "validation", "invalid JSON"))
                return
            headers = {k.lower(): v for k, v in self.headers.items()}
            self._send(proxy.chat(payload, headers))

    return ThreadingHTTPServer((host, port), Handler)
